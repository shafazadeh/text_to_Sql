# src/graph_workflow.py
import os
from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
import json
import sys
from time import sleep
from src.config import settings
from src.security.sql_validator import (
    validate_sql,
    SQLValidationError
)
from typing import TypedDict, Literal
# Add parent directory to path
sys.path.insert(0, '/app')

from src.main import DatabaseQueryAgent
from src.security.risk_policy import classify_query
from langgraph.types import interrupt
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from src.security.risk_policy import (
    classify_query,
    RiskDecision,
)
from src.result_analyzer import ResultAnalyzer
from pydantic import ValidationError

from src.sql_generator import (
    SQLGenerationError,
    UnsupportedQuestionError,
)
import logging


from src.security.data_masking import (
    is_analysis_allowed,
    sanitize_results,
)

class GraphState(TypedDict):
    logger = logging.getLogger(__name__)
    """State for the graph workflow"""
    question: str
    schema: List[dict]
    sql_query: str
    results: List[dict]
    analysis: str
    analysis_source: Literal[
    "none",
    "llm",
    "local",
    "fallback"
    ]
    error: str
    user_id: str
    can_read_sensitive: bool

    risk_level: Literal["allow", "review", "deny"]

    approval_status: Literal[
        "not_required",
        "pending",
        "approved",
        "rejected"
    ]
class DatabaseGraphWorkflow:
    """LangGraph workflow for database queries"""
    
   
    def __init__(self, agent: DatabaseQueryAgent):

        self.agent = agent

        self.llm = ChatOpenAI(
            model=settings.llm_model,
            temperature=0,
            api_key=settings.api_key.get_secret_value(),
            base_url=settings.llm_base_url,
            timeout=30,
            max_retries=2,
        )

        self.result_analyzer = ResultAnalyzer(self.llm)

        self.workflow = self._create_workflow()
        
    def _create_workflow(self):
        workflow = StateGraph(GraphState)

        workflow.add_node("fetch_schema", self.fetch_schema)
        workflow.add_node("generate_sql", self.generate_sql)
        workflow.add_node("validate_sql", self.validate_query)
        workflow.add_node("assess_risk", self.assess_risk)
        workflow.add_node("human_approval", self.human_approval)
        workflow.add_node("execute_query", self.execute_query)
        workflow.add_node("analyze_results", self.analyze_results)
        workflow.add_node("handle_error", self.handle_error)

        workflow.add_edge(START, "fetch_schema")

        def check_error(state):
            return "error" if state.get("error") else "success"

        workflow.add_conditional_edges(
            "fetch_schema",
            check_error,
            {
                "success": "generate_sql",
                "error": "handle_error"
            }
        )

        workflow.add_conditional_edges(
            "generate_sql",
            check_error,
            {
                "success": "validate_sql",
                "error": "handle_error"
            }
        )

        workflow.add_conditional_edges(
            "validate_sql",
            check_error,
            {
                "success": "assess_risk",
                "error": "handle_error"
            }
        )

        workflow.add_conditional_edges(
            "assess_risk",
            self.route_risk,
            {
                "allow": "execute_query",
                "review": "human_approval",
                "deny": "handle_error"
            }
        )

        workflow.add_conditional_edges(
            "human_approval",
            self.route_approval,
            {
                "approved": "execute_query",
                "rejected": "handle_error"
            }
        )

        workflow.add_conditional_edges(
            "execute_query",
            check_error,
            {
                "success": "analyze_results",
                "error": "handle_error"
            }
        )

        workflow.add_edge("analyze_results", END)
        workflow.add_edge("handle_error", END)

        return workflow.compile(
            checkpointer=InMemorySaver()
        )
        
    def fetch_schema(self, state: GraphState) -> GraphState:
        """Fetch database schema"""
        try:
            schema = self.agent.get_schema()
            state["schema"] = schema
        except Exception as e:
            state["error"] = f"Schema fetch failed: {str(e)}"
        return state
    
    
    def generate_sql(self, state: GraphState) -> dict:

        try:

            sql_query = self.agent.generate_sql(
                question=state["question"],
                schema=state["schema"],
            )

            return {
                "sql_query": sql_query,
                "error": "",
            }

        except UnsupportedQuestionError:

            return {
                "sql_query": "",
                "error": "Unsupported database question",
            }

        except (SQLGenerationError, ValidationError):

            logger.warning(
                "LLM returned invalid structured output"
            )

            return {
                "sql_query": "",
                "error": "Invalid structured output",
            }

        except Exception as exc:

            logger.warning(
                "SQL generation failed: %s",
                type(exc).__name__,
            )

            return {
                "sql_query": "",
                "error": "SQL generation failed",
            }


    def validate_query(self, state: GraphState) -> dict:
        try:
            sql = validate_sql(state["sql_query"])

            return {
                "sql_query": sql,
                "error": ""
            }

        except SQLValidationError as exc:
            return {"error": str(exc)}
    def assess_risk(self, state: GraphState) -> dict:

        decision = classify_query(
            sql=state["sql_query"],
            can_read_sensitive=state["can_read_sensitive"]
        )

        if decision == RiskDecision.DENY:
            return {
                "risk_level": "deny",
                "approval_status": "not_required",
                "error": "Query denied by security policy"
            }

        return {
            "risk_level": decision.value,
            "approval_status": (
                "pending"
                if decision == RiskDecision.REVIEW
                else "not_required"
            ),
            "error": ""
        }
    def execute_query(self, state: GraphState) -> dict:

        try:
            results = self.agent.execute_query(
                query=state["sql_query"],
                can_read_sensitive=state["can_read_sensitive"],
                verified_approval=(
                    state["approval_status"] == "approved"
                ),
            )

            return {
                "results": results,
                "error": ""
            }

        except Exception as exc:
            return {
                "results": [],
                "error": f"Query execution failed: {str(exc)}"
            }
        
    def human_approval(self, state: GraphState) -> dict:
        decision = interrupt({
            "type": "sql_approval",
            "question": state["question"],
            "sql_query": state["sql_query"],
            "risk_level": state["risk_level"],
            "message": "This query requires human approval."
        })

        if decision == "approve":
            return {"approval_status": "approved"}

        return {
            "approval_status": "rejected",
            "error": "Query was rejected by reviewer"
        }

    def route_risk(self, state: GraphState) -> str:
        return state["risk_level"]


    def route_approval(self, state: GraphState) -> str:
        if state["approval_status"] == "approved":
            return "approved"

        return "rejected"
    
    def analyze_results(self, state: GraphState) -> dict:

        results = state["results"]

        local_summary = (
            f"درخواست با موفقیت اجرا شد و "
            f"{len(results)} ردیف بازگردانده شد."
        )

        # تحلیل غیرفعال است
        if not settings.enable_llm_analysis:

            return {
                "analysis": local_summary,
                "analysis_source": "local"
            }

        # دیتابیس نتیجه‌ای نداشته است
        if not results:

            return {
                "analysis": "هیچ نتیجه‌ای یافت نشد.",
                "analysis_source": "local"
            }

        # داده حساس نباید به LLM خارجی ارسال شود
        if state["risk_level"] != "allow":

            return {
                "analysis": (
                    local_summary
                    + " تحلیل خارجی برای این داده‌ها غیرفعال است."
                ),
                "analysis_source": "local"
            }

        # بررسی مجوز ارسال داده به LLM
        if not is_analysis_allowed(state["sql_query"]):

            return {
                "analysis": local_summary,
                "analysis_source": "local"
            }

        try:

            safe_results = sanitize_results(results)

        except ValueError:

            return {
                "analysis": (
                    local_summary
                    + " داده‌ها شرایط تحلیل خارجی را ندارند."
                ),
                "analysis_source": "local"
            }

        try:

            analysis = self.result_analyzer.analyze(
                results=safe_results
            )

            return {
                "analysis": analysis,
                "analysis_source": "llm"
            }

        except Exception as exc:

            logger.warning(
                "Result analysis failed: %s",
                type(exc).__name__
            )

            return {
                "analysis": (
                    local_summary
                    + " تحلیل هوشمند در حال حاضر در دسترس نیست."
                ),
                "analysis_source": "fallback"
            }

    
    def handle_error(self, state: GraphState) -> GraphState:
        """Handle errors in the workflow"""
        print(f"❌ Error occurred: {state.get('error', 'Unknown error')}")
        return state
    
    def check_sql_generation(self, state: GraphState) -> str:
        """Check if SQL generation was successful"""
        return "error" if state.get("error") else "success"
    
    def check_execution(self, state: GraphState) -> str:
        """Check if query execution was successful"""
        return "error" if state.get("error") else "success"
    
    def run(self, question: str) -> GraphState:
        """Run the workflow"""
        initial_state = {
            "question": question,
            "schema": [],
            "sql_query": "",
            "results": [],
            "analysis": "",
            "error": ""
        }
        
        return self.workflow.invoke(initial_state)


# Demo usage
def main():
    """Main function for testing the graph workflow"""
    
    print("🔄 LangGraph Workflow Demo")
    print("=" * 60)
    
    try:
        agent = DatabaseQueryAgent()
        graph_workflow = DatabaseGraphWorkflow(agent)
        
        questions = [
            "What are the top 3 products by total sales revenue?",
            "Show me users who have made more than 2 orders",
            "What is the average product rating by category?"
        ]
        
        for i, question in enumerate(questions, 1):
            print(f"\n📝 Query {i}: {question}")
            print("-" * 60)
            
            result = graph_workflow.run(question)
            
            if result.get("error"):
                print(f"❌ Error: {result['error']}")
            else:
                print(f"🔍 SQL: {result['sql_query']}")
                print(f"📊 Results: {len(result['results'])} rows")
                print(f"\n💡 Analysis:\n{result['analysis']}")
                
    except ValueError as e:
        print(f"❌ Error: {e}")
        print("Please set API_KEY environment variable")
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")


if __name__ == "__main__":
    main()
