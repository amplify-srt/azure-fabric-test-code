# api_server_non_streaming.py
"""
FastAPI server with LangChain for SQL query generation and execution (non-streaming, plain JSON)
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import os
import json
import requests

from dotenv import load_dotenv

from custom_logger import get_api_logger

logger = get_api_logger()

from langchain_openai import AzureChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from fabric_sql_tool import FabricSQLTool

from jinja2 import Template
import pandas as pd

# ---------- PROMPT + SCHEMA CONTEXT SETUP ----------

data_dict = pd.read_csv("data_dictionary.csv", encoding="cp1252")

context_lines = []
for _, row in data_dict.iterrows():
    context_lines.append(
        f"Table: {row['table_nm']} | "
        f"Column: {row['column_nm']} ({row['data_typ']}) - {row['description']}"
    )

schema_context = "\n".join(context_lines)

with open("system_prompt.txt", "r", encoding="utf-8", errors="replace") as f:
    system_prompt_raw = f.read()

system_prompt_text = Template(system_prompt_raw).render(context=schema_context)

sql_generation_prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt_text),
    ("user", "{user_input}")
])

# ---------- FASTAPI + LLM INIT ----------

load_dotenv()
logger.info("Environment variables loaded")

app = FastAPI(title="Fabric SQL Query API (Non-Streaming)")
logger.info("FastAPI application initialized")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    user_input: str
    context: Optional[str] = ""

logger.info("Initializing SQL generator LLM with Azure OpenAI...")
sql_generator_llm = AzureChatOpenAI(
    azure_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
    api_version=os.getenv("OPENAI_API_VERSION"),
    openai_api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    openai_api_version=os.getenv("OPENAI_API_VERSION"),
    temperature=0,
    max_tokens=None,
    timeout=None,
    max_retries=2,
)

logger.info("LLM initialized with Azure OpenAI")

logger.info("Initializing Fabric SQL Tool...")
fabric_tool = FabricSQLTool()
logger.info("Fabric SQL Tool initialized")

# ---------- CORE PIPELINE (NON-STREAMING) ----------

async def generate_and_execute(user_input: str, context: str):
    """
    Step 1: Generate SQL with LLM
    Step 2: Execute SQL directly with FabricSQLTool
    Return all results as a single JSON object.
    """
    logger.info(f"Starting query processing. User input: {user_input[:100]}...")
    response = {
        "stages": {
            "sql_generation": {"status": "started"},
            "sql_execution": {"status": "pending"}
        }
    }
    try:
        # --- STEP 1: SQL GENERATION ---
        logger.debug("Starting SQL generation stage")
        sql_chain = sql_generation_prompt | sql_generator_llm | StrOutputParser()

        sql_query = ""
        async for chunk in sql_chain.astream({"user_input": user_input, "context": context}):
            sql_query += chunk

        final_sql = sql_query.strip()
        logger.info(f"SQL query generated: {final_sql}")
        response["stages"]["sql_generation"] = {
            "status": "completed",
            "sql_query": final_sql
        }

        # --- STEP 2: SQL EXECUTION ---
        logger.debug("Starting SQL execution stage")
        response["stages"]["sql_execution"]["status"] = "started"

        logger.info("Calling FabricSQLTool._run with generated SQL")
        raw_result = fabric_tool._run(final_sql)

        try:
            parsed_result = json.loads(raw_result)
        except Exception:
            logger.warning("Result from FabricSQLTool is not valid JSON; sending as raw text")
            parsed_result = {"raw": raw_result}

        response["stages"]["sql_execution"] = {
            "status": "completed",
            "result": parsed_result
        }
        response["status"] = "success"
        return response

    except Exception as e:
        logger.error(f"Error during query processing: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "message": str(e)
        }

@app.post("/query")
async def query(request: QueryRequest):
    logger.info(f"Received query request: {request.user_input[:50]}...")
    return await generate_and_execute(request.user_input, request.context)

@app.get("/health")
async def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting FastAPI server on http://0.0.0.0:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)

response = requests.post(
    "http://localhost:8000/query",
    json={"user_input": "your question", "context": ""}
)
print(response.json())