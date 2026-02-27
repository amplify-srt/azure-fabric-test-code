# fabric_sql_tool.py
"""
LangChain tool for executing SQL queries on Fabric SQL endpoint
"""
import struct
import pyodbc
import pandas as pd
from azure.identity import ClientSecretCredential
from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import os

# Import custom logger
from custom_logger import get_tool_logger

# Initialize logger
logger = get_tool_logger()


class FabricSQLInput(BaseModel):
    """Input schema for FabricSQLTool"""
    sql_query: str = Field(description="SQL query to execute on Fabric SQL endpoint")


class FabricSQLTool(BaseTool):
    """Tool for executing SQL queries on Microsoft Fabric SQL endpoint"""
    
    name: str = "fabric_sql_query"
    description: str = (
        "Execute SQL queries on Microsoft Fabric SQL endpoint. "
        "Input should be a valid SQL query string. "
        "Returns the query results as a JSON string."
    )
    args_schema: Type[BaseModel] = FabricSQLInput
    
    # Configuration
    sql_server: str = Field(default_factory=lambda: os.getenv("SQL_SERVER"))
    sql_database: str = Field(default_factory=lambda: os.getenv("SQL_DATABASE"))
    tenant_id: str = Field(default_factory=lambda: os.getenv("TENANT_ID"))
    client_id: str = Field(default_factory=lambda: os.getenv("CLIENT_ID"))
    client_secret: str = Field(default_factory=lambda: os.getenv("CLIENT_SECRET"))
    
    def _run(self, sql_query: str) -> str:
        """Execute the SQL query and return results"""
        logger.info(f"Executing SQL query: {sql_query[:100]}...")
        try:
            # Acquire token for Azure SQL / Fabric SQL endpoint
            SCOPE = "https://database.windows.net/.default"
            
            logger.debug("Acquiring Azure credential token...")
            credential = ClientSecretCredential(
                tenant_id=self.tenant_id,
                client_id=self.client_id,
                client_secret=self.client_secret
            )
            token = credential.get_token(SCOPE).token
            logger.debug("Token acquired successfully")
            
            # Prepare token in the format ODBC driver expects
            SQL_COPT_SS_ACCESS_TOKEN = 1256
            token_bytes = token.encode("utf-16-le")
            token_struct = struct.pack("<I", len(token_bytes)) + token_bytes
            
            conn_str = (
                "Driver={ODBC Driver 18 for SQL Server};"
                f"Server=tcp:{self.sql_server},1433;"
                f"Database={self.sql_database};"
                "Encrypt=yes;"
                "TrustServerCertificate=no;"
            )
            
            # Execute query
            logger.debug(f"Connecting to Fabric SQL endpoint: {self.sql_server}")
            conn = pyodbc.connect(conn_str, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct})
            logger.debug("Connection established, executing query...")
            df = pd.read_sql_query(sql_query, conn)
            logger.info(f"Query executed successfully. Rows returned: {len(df)}")
            conn.close()
            logger.debug("Database connection closed")
            
            # Convert to JSON
            result = df.to_json(orient='records', indent=2)
            logger.debug("Results converted to JSON format")
            return result
            
        except Exception as e:
            logger.error(f"Error executing SQL query: {str(e)}", exc_info=True)
            return f"Error executing SQL query: {str(e)}"
    
    async def _arun(self, sql_query: str) -> str:
        """Async version - not implemented, falls back to sync"""
        return self._run(sql_query)
