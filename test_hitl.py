from uuid import uuid4

from langgraph.types import Command

from src.main import DatabaseQueryAgent
from src.graph_workflow import DatabaseGraphWorkflow


agent = DatabaseQueryAgent()
graph_workflow = DatabaseGraphWorkflow(agent)

config = {
    "configurable": {
        "thread_id": str(uuid4())
    }
}

question = input("Enter your question: ")

initial_state = {
    "question": question,
    "schema": [],
    "sql_query": "",
    "results": [],
    "analysis": "",
    "error": "",
    "user_id": "demo-user",
    "can_read_sensitive": True,
    "risk_level": "deny",
    "approval_status": "not_required",
}

result = graph_workflow.workflow.invoke(
    initial_state,
    config=config
)

if result.get("__interrupt__"):
    approval_request = result["__interrupt__"][0].value

    print("\n===== HUMAN APPROVAL REQUIRED =====")

    print("Question:", approval_request["question"])
    print("SQL:", approval_request["sql_query"])
    print("Risk:", approval_request["risk_level"])

    answer = input("\nApprove query? (y/n): ")

    decision = (
        "approve"
        if answer.strip().lower() == "y"
        else "reject"
    )

    result = graph_workflow.workflow.invoke(
        Command(resume=decision),
        config=config
    )

print("\n===== FINAL STATE =====")

for key, value in result.items():
    print(f"{key}: {value}")
