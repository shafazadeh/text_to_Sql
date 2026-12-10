# src/main.py
import os
import json
from typing import List, Dict, Any
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage, SystemMessage
import sqlite3
from time import sleep

# Database configuration for Legion-MCP
DB_CONFIG = {
    "database": "database/sample.db"
}

class DatabaseQueryAgent:
    """Agent that uses LangChain to interact with SQLite via Legion-MCP concepts"""
    
   
    def __init__(self, db_path: str = "database/sample.db"):
        self.db_path = db_path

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

        
    def get_schema(self) -> List[Dict[str, Any]]:
        """Get database schema in Legion-MCP format"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        schema = []
        for (table_name,) in tables:
            # Get column information
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            
            table_info = {
                "name": table_name,
                "columns": [
                    {
                        "name": col[1],
                        "type": col[2],
                        "nullable": not col[3],
                        "primary_key": bool(col[5])
                    }
                    for col in columns
                ]
            }
            schema.append(table_info)
        
        conn.close()
        return schema
    
    def execute_query(self, query: str) -> List[Dict[str, Any]]:
        """Execute SQL query and return results"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        try:
            cursor.execute(query)
            results = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return results
        except Exception as e:
            conn.close()
            raise Exception(f"Query execution failed: {str(e)}")
    
    def _format_schema_for_prompt(self, schema: List[Dict[str, Any]]) -> str:
        """Format schema in a way that doesn't conflict with prompt templates"""
        formatted_tables = []
        for table in schema:
            table_str = f"Table: {table['name']}\nColumns:\n"
            for col in table['columns']:
                col_str = f"  - {col['name']} ({col['type']})"
                if col['primary_key']:
                    col_str += " [PRIMARY KEY]"
                if not col['nullable']:
                    col_str += " [NOT NULL]"
                table_str += col_str + "\n"
            formatted_tables.append(table_str)
        return "\n".join(formatted_tables)
    
    def natural_language_query(self, question: str) -> Dict[str, Any]:
        """Convert natural language to SQL and execute"""
        
        schema = self.get_schema()
        schema_str = self._format_schema_for_prompt(schema)
        
        # Use a simpler approach without JSON in the prompt
        system_message = """You are a SQL expert. Convert natural language questions to SQL queries.

Database Schema:
{schema}

Rules:
1. Generate valid SQLite queries only
2. Use proper JOIN syntax when needed
3. Return only the SQL query without explanation or markdown
4. Use appropriate WHERE clauses for filtering
5. Add ORDER BY and LIMIT when relevant
6. Do not include any text before or after the SQL query
"""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", "Question: {question}\n\nSQL Query:")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({
            "schema": schema_str,
            "question": question
        })
        sql_query = response.content.strip()
        
        # Clean up the query
        if sql_query.startswith("```sql"):
            sql_query = sql_query[6:]
        if sql_query.startswith("```"):
            sql_query = sql_query[3:]
        if sql_query.endswith("```"):
            sql_query = sql_query[:-3]
        sql_query = sql_query.strip()
        
        # Remove any trailing semicolon
        if sql_query.endswith(";"):
            sql_query = sql_query[:-1]
        
        # Execute the query
        results = self.execute_query(sql_query)
        
        return {
            "question": question,
            "sql_query": sql_query,
            "results": results,
            "count": len(results)
        }
    
    def describe_table(self, table_name: str) -> Dict[str, Any]:
        """Get detailed table description"""
        schema = self.get_schema()
        table_info = next((t for t in schema if t["name"] == table_name), None)
        
        if not table_info:
            raise ValueError(f"Table '{table_name}' not found")
        
        # Get sample data
        sample_query = f"SELECT * FROM {table_name} LIMIT 5"
        sample_data = self.execute_query(sample_query)
        
        # Get row count
        count_query = f"SELECT COUNT(*) as count FROM {table_name}"
        count_result = self.execute_query(count_query)
        
        return {
            "table_name": table_name,
            "columns": table_info["columns"],
            "row_count": count_result[0]["count"],
            "sample_data": sample_data
        }


def main():
    """Main function demonstrating the agent"""
    print("=" * 60)
    
    try:
        agent = DatabaseQueryAgent()
    except ValueError as e:
        print(f"❌ Error: {e}")
        print("Please set OPENAI_API_KEY environment variable")
        return
    
    # Example queries
    queries = [
        "Show me all users",
        "What are the top 5 most expensive products?",
        "How many orders has each user placed?",
        "What is the average rating for each product?",
        "Show me completed orders with user and product details"
    ]
    
    for i, question in enumerate(queries, 1):
        print(f"\n📝 Query {i}: {question}")
        print("-" * 60)
        
        try:
            result = agent.natural_language_query(question)
            print(f"🔍 SQL: {result['sql_query']}")
            print(f"📊 Results ({result['count']} rows):")
            
            for row in result['results'][:5]:  # Show first 5 results
                print(f"   {row}")
            
            if result['count'] > 5:
                print(f"   ... and {result['count'] - 5} more rows")
                
        except Exception as e:
            print(f"❌ Error: {str(e)}")

    # Describe a table
    print("\n" + "=" * 60)
    print("📋 Table Description: products")
    print("-" * 60)
    
    try:
        table_desc = agent.describe_table("products")
        print(f"Columns: {len(table_desc['columns'])}")
        print(f"Total Rows: {table_desc['row_count']}")
        print("\nColumn Details:")
        for col in table_desc['columns']:
            pk = " [PRIMARY KEY]" if col['primary_key'] else ""
            nullable = " [NULLABLE]" if col['nullable'] else " [NOT NULL]"
            print(f"  - {col['name']} ({col['type']}){pk}{nullable}")
        
        print("\nSample Data:")
        for row in table_desc['sample_data']:
            print(f"  {row}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")


if __name__ == "__main__":
    main()
