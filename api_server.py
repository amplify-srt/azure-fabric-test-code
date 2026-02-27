# api_server.py
"""
FastAPI server with LangChain for SQL query generation and execution with streaming
"""
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import os
import json

from dotenv import load_dotenv

# Import custom logger
from custom_logger import get_api_logger

# Initialize logger
logger = get_api_logger()

from langchain_openai import ChatOpenAI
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

app = FastAPI(title="Fabric SQL Query API")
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



# Initialize ChatOpenAI for Azure OpenAI
logger.info("Initializing SQL generator LLM with Azure OpenAI...")
# sql_generator_llm = ChatOpenAI(
#     openai_api_base=os.getenv("AZURE_OPENAI_ENDPOINT"),
#     api_key=os.getenv("AZURE_OPENAI_API_KEY"),
#     api_version=os.getenv("OPENAI_API_VERSION"),
#     model=os.getenv("AZURE_OPENAI_MODEL"),
#     deployment_name=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
#     temperature=0,
#     streaming=True
# )

from langchain_openai import AzureChatOpenAI

sql_generator_llm = AzureChatOpenAI(
    azure_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
    api_version=os.getenv("OPENAI_API_VERSION"),  # or your api version
    openai_api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    openai_api_version=os.getenv("OPENAI_API_VERSION"),
    temperature=0,
    max_tokens=None,
    timeout=None,
    max_retries=2,
    # other params...
)

logger.info("LLM initialized with Azure OpenAI")

logger.info("Initializing Fabric SQL Tool...")
fabric_tool = FabricSQLTool()
logger.info("Fabric SQL Tool initialized")


# ---------- CORE PIPELINE (STREAMING) ----------

async def generate_and_execute_streaming(user_input: str, context: str):
    """
    Step 1: Generate SQL with LLM
    Step 2: Execute SQL directly with FabricSQLTool
    Stream progress + final results as NDJSON.
    """
    logger.info(f"Starting query processing. User input: {user_input[:100]}...")
    try:
        # --- STEP 1: SQL GENERATION ---
        logger.debug("Starting SQL generation stage")
        yield json.dumps({"stage": "sql_generation", "status": "started"}) + "\n"

        sql_chain = sql_generation_prompt | sql_generator_llm | StrOutputParser()

        sql_query = ""
        async for chunk in sql_chain.astream({"user_input": user_input, "context": context}):
            sql_query += chunk
            # stream partial tokens so user sees query forming
            yield json.dumps({"stage": "sql_generation", "content": chunk}) + "\n"

        final_sql = sql_query.strip()
        logger.info(f"SQL query generated: {final_sql}")
        yield json.dumps({
            "stage": "sql_generation",
            "status": "completed",
            "sql_query": final_sql
        }) + "\n"

        # --- STEP 2: SQL EXECUTION ---
        logger.debug("Starting SQL execution stage")
        yield json.dumps({"stage": "sql_execution", "status": "started"}) + "\n"

        logger.info("Calling FabricSQLTool._run with generated SQL")
        raw_result = fabric_tool._run(final_sql)   # returns JSON string OR error string

        # Try to parse JSON; if it fails, wrap raw text
        try:
            parsed_result = json.loads(raw_result)
        except Exception:
            logger.warning("Result from FabricSQLTool is not valid JSON; sending as raw text")
            parsed_result = {"raw": raw_result}

        # Stream the result
        yield json.dumps({
            "stage": "sql_execution",
            "status": "data",
            "result": parsed_result
        }) + "\n"

        logger.info("SQL execution completed successfully")
        yield json.dumps({"stage": "sql_execution", "status": "completed"}) + "\n"

        logger.info("Query processing completed successfully")
        yield json.dumps({"stage": "complete", "status": "success"}) + "\n"

    except Exception as e:
        logger.error(f"Error during query processing: {str(e)}", exc_info=True)
        yield json.dumps({"stage": "error", "message": str(e)}) + "\n"


@app.post("/query/stream")
async def query_stream(request: QueryRequest):
    logger.info(f"Received query stream request: {request.user_input[:50]}...")
    return StreamingResponse(
        generate_and_execute_streaming(request.user_input, request.context),
        media_type="application/x-ndjson",
    )


@app.get("/health")
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting FastAPI server on http://0.0.0.0:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
