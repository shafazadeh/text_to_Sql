# src/api_server.py
import os
import sys
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uvicorn

# Add parent directory to path
sys.path.insert(0, '/app')

from src.main import DatabaseQueryAgent
from src.graph_workflow import DatabaseGraphWorkflow

app = FastAPI(
    title="Database MCP API",
    description="API for querying SQLite database using LangChain and LangGraph",
    version="1.0.0"
)

# Initialize agent
db_path = os.getenv("DB_PATH", "/app/database/sample.db")

try:
    agent = DatabaseQueryAgent(db_path=db_path)
    graph_workflow = DatabaseGraphWorkflow(agent)
    print(f"✅ Agent initialized with database: {db_path}")
except Exception as e:
    print(f"⚠️ Warning: Could not initialize agent: {e}")
    agent = None
    graph_workflow = None


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    question: str
    sql_query: str
    results: List[Dict[str, Any]]
    count: int


class GraphQueryResponse(BaseModel):
    question: str
    sql_query: str
    results: List[Dict[str, Any]]
    analysis: str
    error: Optional[str] = None


class TableInfo(BaseModel):
    table_name: str
    columns: List[Dict[str, Any]]
    row_count: int
    sample_data: List[Dict[str, Any]]


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Database MCP API",
        "version": "1.0.0",
        "status": "running" if agent else "not initialized",
        "endpoints": {
            "health": "/health",
            "schema": "/schema",
            "query": "/query",
            "graph_query": "/graph-query",
            "table": "/table/{table_name}",
            "tables": "/tables"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    if not agent:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        schema = agent.get_schema()
        return {
            "status": "healthy",
            "database": "connected",
            "tables": len(schema)
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")


@app.get("/schema")
async def get_schema():
    """Get database schema"""
    if not agent:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        schema = agent.get_schema()
        return {"schema": schema}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tables")
async def list_tables():
    """List all tables"""
    if not agent:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        schema = agent.get_schema()
        tables = [{"name": table["name"], "columns": len(table["columns"])} for table in schema]
        return {"tables": tables, "count": len(tables)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/table/{table_name}", response_model=TableInfo)
async def get_table_info(table_name: str):
    """Get detailed information about a specific table"""
    if not agent:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        info = agent.describe_table(table_name)
        return info
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query", response_model=QueryResponse)
async def execute_query(request: QueryRequest):
    """Execute a natural language query"""
    if not agent:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        result = agent.natural_language_query(request.question)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/graph-query", response_model=GraphQueryResponse)
async def execute_graph_query(request: QueryRequest):
    """Execute a query using LangGraph workflow"""
    if not graph_workflow:
        raise HTTPException(status_code=503, detail="Graph workflow not initialized")
    
    try:
        result = graph_workflow.run(request.question)
        return {
            "question": result["question"],
            "sql_query": result["sql_query"],
            "results": result["results"],
            "analysis": result["analysis"],
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    
    print(f"🚀 Starting API server on {host}:{port}")
    print(f"📊 Database: {db_path}")
    print(f"📖 API docs: http://{host}:{port}/docs")
    
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info"
    )