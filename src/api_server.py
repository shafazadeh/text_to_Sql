
from hashlib import sha256
from threading import RLock
from time import time
from uuid import uuid4

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from langgraph.types import Command

from src.config import settings
from src.main import DatabaseQueryAgent
from src.graph_workflow import DatabaseGraphWorkflow

from src.security.authorization import (
    Principal,
    get_current_user,
    require_approver,
)
import logging

from src.security.audit import audit_event
from typing import Any, Literal

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Secure Database API")

agent = DatabaseQueryAgent(
    db_path=str(settings.db_path)
)

graph_workflow = DatabaseGraphWorkflow(agent)

graph = graph_workflow.workflow

requests: dict = {}
request_lock = RLock()

APPROVAL_TTL = 300


class QueryRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=settings.max_question_length
    )

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )



class QueryResponse(BaseModel):

    query_id: str

    status: str

    question: str = ""

    sql_query: str = ""

    results: list[dict[str, Any]] = Field(
        default_factory=list
    )

    count: int = 0

    analysis: str = ""

    analysis_source: Literal[
        "none",
        "llm",
        "local",
        "fallback"
    ] = "none"

    error: str | None = None

def hash_sql(sql: str) -> str:
    return sha256(sql.encode("utf-8")).hexdigest()


def build_state(
    question: str,
    user: Principal,
    
) -> dict:

    return {
      "question": question,
        "schema": [],
        "sql_query": "",
        "results": [],
        "analysis": "",
        "analysis_source": "none",  
        "error": "",
        "user_id": user.user_id,
        "can_read_sensitive": user.can_read_sensitive,
        "risk_level": "deny",
        "approval_status": "not_required",
    }


def finalize(record: dict, result: dict):

    record["result"] = result

    if result.get("error"):
        record["status"] = "failed"
    else:
        record["status"] = "completed"


@app.get("/health")
def health():
    return {"status": "running"}


@app.post(
    "/queries",
    status_code=201,
    response_model=QueryResponse
)
def create_query(
    body: QueryRequest,
    user: Principal = Depends(get_current_user),
):

    query_id = str(uuid4())
    audit_event(
        event="QUERY_REQUESTED",
        query_id=query_id,
        user_id=user.user_id,
    )
    config = {
        "configurable": {
            "thread_id": query_id
        }
    }

    initial_state = build_state(
        body.question,
        user
    )

    result = graph.invoke(
        initial_state,
        config=config
    )

    record = {
        "id": query_id,
        "owner_id": user.user_id,
        "config": config,
        "status": "created",
        "sql_hash": None,
        "result": None,
        "reviewer_id": None,
        "expires_at": None,
    }

    if result.get("__interrupt__"):

        approval = result["__interrupt__"][0].value

        record["status"] = "pending_approval"

        record["sql_hash"] = hash_sql(
            approval["sql_query"]
        )

        record["approval_request"] = approval

        record["expires_at"] = (
            time() + APPROVAL_TTL
        )
        audit_event(
            event="APPROVAL_REQUESTED",
            query_id=query_id,
            user_id=user.user_id,
            sql_hash=record["sql_hash"],
        )
    else:
        finalize(record, result)

    with request_lock:
        requests[query_id] = record

    return build_response(record)

@app.get(
    "/queries/{query_id}",
    response_model=QueryResponse
)
def get_query(
    query_id: str,
    user: Principal = Depends(get_current_user),
):

    with request_lock:

        record = requests.get(query_id)

        if (
            record is None
            or record["owner_id"] != user.user_id
        ):

            raise HTTPException(
                status_code=404,
                detail="Query not found"
            )

    return build_response(record)
    
@app.get("/approvals")
def list_approvals(
    user: Principal = Depends(require_approver),
):

    with request_lock:

        return [
            {
                "query_id": record["id"],
                "requester_id": record["owner_id"],
                "sql_query": record[
                    "approval_request"
                ]["sql_query"],
                "question": record[
                    "approval_request"
                ]["question"],
                "expires_at": record["expires_at"],
            }
            for record in requests.values()
            if (
                record["status"] == "pending_approval"
                and record["owner_id"] != user.user_id
                and record["expires_at"] > time()
            )
        ]


def decide_approval(
    query_id: str,
    decision: str,
    reviewer: Principal,
):

    with request_lock:

        record = requests.get(query_id)

        if record is None:
            raise HTTPException(404, "Query not found")

        if record["status"] != "pending_approval":
            raise HTTPException(
                409, "Approval is no longer pending"
            )

        if record["owner_id"] == reviewer.user_id:
            raise HTTPException(
                403, "Self-approval is not allowed"
            )

        if time() >= record["expires_at"]:
            record["status"] = "expired"
            raise HTTPException(410, "Approval expired")

        snapshot = graph.get_state(
            record["config"]
        )

        sql = snapshot.values["sql_query"]

        if hash_sql(sql) != record["sql_hash"]:
            record["status"] = "failed"
            raise HTTPException(
                409, "SQL has changed"
            )

        record["status"] = "processing"
        record["reviewer_id"] = reviewer.user_id
        audit_event(
            event=(
                "APPROVAL_GRANTED"
                if decision == "approve"
                else "APPROVAL_REJECTED"
            ),
            query_id=query_id,
            user_id=reviewer.user_id,
            sql_hash=record["sql_hash"],
        )
    try:

        result = graph.invoke(
            Command(resume=decision),
            config=record["config"]
        )

        with request_lock:

            if decision == "reject":
                record["status"] = "rejected"
                record["result"] = None
            else:
                finalize(record, result)

    except Exception:

        with request_lock:
            record["status"] = "failed"

        raise HTTPException(
            500, "Workflow execution failed"
        )

    return {
        "query_id": query_id,
        "status": record["status"],
    }


@app.post("/approvals/{query_id}/approve")
def approve_query(
    query_id: str,
    user: Principal = Depends(require_approver),
):

    return decide_approval(
        query_id,
        "approve",
        user
    )


@app.post("/approvals/{query_id}/reject")
def reject_query(
    query_id: str,
    user: Principal = Depends(require_approver),
):

    return decide_approval(
        query_id,
        "reject",
        user
    )


def build_response(record: dict) -> dict:

    result = record.get("result") or {}

    completed = record["status"] == "completed"

    results = (
        result.get("results", [])
        if completed
        else []
    )

    return {
        "query_id": record["id"],
        "status": record["status"],
        "question": result.get("question", ""),
        "sql_query": (
            result.get("sql_query", "")
            if completed
            else ""
        ),
        "results": results,
        "count": len(results),
        "analysis": (
            result.get("analysis", "")
            if completed
            else ""
        ),
        "analysis_source": (
            result.get("analysis_source", "none")
            if completed
            else "none"
        ),
        "error": (
            "Query could not be completed."
            if record["status"] == "failed"
            else None
        ),
    }
