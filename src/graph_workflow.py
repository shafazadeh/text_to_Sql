# src/graph_workflow.py
import os
from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
import json
import sys
from time import sleep

# Add parent directory to path
sys.path.insert(0, '/app')

from src.main import DatabaseQueryAgent


class GraphState(TypedDict):
    """State for the graph workflow"""
    question: str
    schema: List[dict]
    sql_query: str
    results: List[dict]
    analysis: str
    error: str


class DatabaseGraphWorkflow:
    """LangGraph workflow for database queries"""
    
   
    def __init__(self, agent: DatabaseQueryAgent):
        self.agent = agent

        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY environment variable is not set"
            )

        self.llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0.2,
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url="https://api.gapgpt.ir/v1"
        )

        self.workflow = self._create_workflow()

        
    def _create_workflow(self) -> StateGraph:
        """Create the LangGraph workflow"""
        
        workflow = StateGraph(GraphState)
        
        # Add nodes
        workflow.add_node("fetch_schema", self.fetch_schema)
        workflow.add_node("generate_sql", self.generate_sql)
        workflow.add_node("execute_query", self.execute_query)
        workflow.add_node("analyze_results", self.analyze_results)
        workflow.add_node("handle_error", self.handle_error)
        
        # Define edges
        workflow.set_entry_point("fetch_schema")
        workflow.add_edge("fetch_schema", "generate_sql")
        workflow.add_conditional_edges(
            "generate_sql",
            self.check_sql_generation,
            {
                "success": "execute_query",
                "error": "handle_error"
            }
        )
        workflow.add_conditional_edges(
            "execute_query",
            self.check_execution,
            {
                "success": "analyze_results",
                "error": "handle_error"
            }
        )
        workflow.add_edge("analyze_results", END)
        workflow.add_edge("handle_error", END)
        
        return workflow.compile()
    
    def fetch_schema(self, state: GraphState) -> GraphState:
        """Fetch database schema"""
        try:
            schema = self.agent.get_schema()
            state["schema"] = schema
        except Exception as e:
            state["error"] = f"Schema fetch failed: {str(e)}"
        return state
    
    def generate_sql(self, state: GraphState) -> GraphState:
        """Generate SQL from natural language"""
        try:
            result = self.agent.natural_language_query(state["question"])
            state["sql_query"] = result["sql_query"]
        except Exception as e:
            state["error"] = f"SQL generation failed: {str(e)}"
        return state
    
    def execute_query(self, state: GraphState) -> GraphState:
        """Execute the SQL query"""
        try:
            results = self.agent.execute_query(state["sql_query"])
            state["results"] = results
        except Exception as e:
            state["error"] = f"Query execution failed: {str(e)}"
        return state
    
    def analyze_results(self, state: GraphState) -> GraphState:
        """Analyze and summarize results"""
        try:
            prompt = f"""Analyze these query results and provide a clear summary:

Question: {state['question']}
SQL Query: {state['sql_query']}
Results: {json.dumps(state['results'][:10], indent=2)}

Provide a concise analysis of what the data shows."""
            
            message = HumanMessage(content=prompt)
            response = self.llm.invoke([message])
            state["analysis"] = response.content
        except Exception as e:
            state["error"] = f"Analysis failed: {str(e)}"
        return state
    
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
        print("Please set OPENAI_API_KEY environment variable")
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")


if __name__ == "__main__":
    main()
