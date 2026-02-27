import os
import json
import time
import requests
import pandas as pd
import streamlit as st
import os
import json
import time
import requests
import pandas as pd
import streamlit as st

# Import custom logger
from custom_logger import get_streamlit_logger

# Initialize logger
logger = get_streamlit_logger()

# ------------------------
# Ensure session keys are initialized (always do this before reads)
# ------------------------
if "show_chart" not in st.session_state:
    st.session_state["show_chart"] = False

if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []

if "last_sql" not in st.session_state:
    st.session_state["last_sql"] = ""

if "last_result_df" not in st.session_state:
    st.session_state["last_result_df"] = None

if "last_error" not in st.session_state:
    st.session_state["last_error"] = None

if "debug" not in st.session_state:
    st.session_state["debug"] = []


# ------------------------
# Page config
# ------------------------
st.set_page_config(
    page_title="Fabric SQL Query Assistant",
    page_icon="🤖",
    layout="wide"
)
logger.info("Streamlit chat-style app initialized")

def render_auto_chart(df: pd.DataFrame, chart_placeholder):
    """
    Try to create a reasonable visualization from a result DataFrame.
    Heuristics:
      - Prefer a date/period column on X if available
      - Otherwise use first non-numeric column as X
      - Use first numeric column as Y
      - Aggregate Y by X (sum) if needed
    """
    if df is None or df.empty or chart_placeholder is None:
        return

    # Work on a copy so we don't mutate session state df
    data = df.copy()

    # Identify numeric vs non-numeric columns
    numeric_cols = data.select_dtypes(include="number").columns.tolist()
    if not numeric_cols:
        # Nothing numeric → nothing sensible to plot
        return

    non_numeric_cols = [c for c in data.columns if c not in numeric_cols]

    # Try to guess a time/period column
    date_like_candidates = [
        c for c in data.columns
        if any(
            key in c.lower()
            for key in ["date", "month", "year", "monthkey", "scan_date", "created_at", "data_as_of"]
        )
    ]

    x_col = None
    y_col = numeric_cols[0]  # first numeric by default

    # Prefer date/period column if present
    if date_like_candidates:
        x_col = date_like_candidates[0]
        # Try parse to datetime if it's not obviously numeric period
        if not pd.api.types.is_datetime64_any_dtype(data[x_col]):
            try:
                data[x_col] = pd.to_datetime(data[x_col], errors="ignore")
            except Exception:
                pass
    # Else use first non-numeric column as category
    elif non_numeric_cols:
        x_col = non_numeric_cols[0]
    else:
        # Only numeric columns and no categorical key → skip
        return

    # If we have both X and Y, aggregate (if many rows) and plot
    try:
        grouped = data.groupby(x_col)[y_col].sum().reset_index()
    except Exception:
        # If grouping fails for some reason, bail out
        return

    # Render chart
    with chart_placeholder:
        st.markdown(f"**Suggested chart:** {y_col} by {x_col}")
        # If x looks like a date/period, line chart makes sense
        if pd.api.types.is_datetime64_any_dtype(grouped[x_col]) or "date" in x_col.lower():
            st.line_chart(grouped.set_index(x_col)[y_col])
        else:
            st.bar_chart(grouped.set_index(x_col)[y_col])


# ------------------------
# Global CSS to mimic ChatGPT look
# ------------------------
st.markdown(
    """
    <style>
    /* Main app background (light grey like ChatGPT) */
    [data-testid="stAppViewContainer"] {
        background-color: #f7f7f8;
    }

    /* Center content and limit width like ChatGPT */
    .main .block-container {
        max-width: 950px;
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        margin: 0 auto;
    }

    /* Dark sidebar like ChatGPT */
    [data-testid="stSidebar"] {
        background-color: #202123;
    }
    /* Sidebar text white, but keep inputs visible */
    [data-testid="stSidebar"] *:not(input):not(textarea) {
        color: #ffffff !important;
    }

    /* Title styling */
    .app-title {
        text-align: center;
        font-size: 1.8rem;
        font-weight: 600;
        margin-bottom: 0.25rem;
    }
    .app-subtitle {
        text-align: center;
        font-size: 0.95rem;
        color: #6b6b7b;
        margin-bottom: 1.5rem;
    }

    /* Expander cards (SQL + Results) */
    [data-testid="stExpander"] {
        border-radius: 18px;
        border: 1px solid #e5e5e5;
        background-color: #ffffff;
    }

    /* Dataframe card */
    [data-testid="stDataFrame"] {
        background-color: #ffffff;
        border-radius: 12px;
        border: 1px solid #e5e5e5;
        padding: 0.25rem;
    }

    /* Chat input area like ChatGPT bottom bar */
    [data-testid="stChatInput"] {
        background-color: #f7f7f8;
        border-top: 1px solid #e5e5e5;
    }
    [data-testid="stChatInput"] textarea {
        border-radius: 999px !important;
        border: 1px solid #d9d9e3 !important;
        background-color: #ffffff !important;
        padding-left: 1.2rem !important;
        padding-right: 1.2rem !important;
    }

    /* Remove default button styles inside chat input */
    [data-testid="stChatInput"] button {
        border-radius: 999px !important;

    /* Sidebar input field styling (HIGH PRIORITY SELECTORS) */
    [data-testid="stSidebar"] .stTextInput > div > div > input {
        background-color: #3a3b3c !important;
        color: #d1d1d1 !important;  /* <-- Grey text */
        border: 1px solid #5a5a5a !important;
        border-radius: 6px !important;
    }

    [data-testid="stSidebar"] .stTextInput > div > div > input::placeholder {
        color: #9e9e9e !important;   /* softer grey for placeholder */
    }


    
    </style>
    """,
    unsafe_allow_html=True,
)

# ------------------------
# Constants / Example Questions
# ------------------------
EXAMPLE_QUESTIONS = [
    "Show me the top 10 households by total assets.",
    "Give me the total AUM by advisor for the last quarter.",
    "List all accounts with negative cash balance.",
    "Show monthly performance for each strategy for the last 12 months.",
    "Give me clients with more than 3 accounts and total AUM > 1 Cr."
]

# ------------------------
# Sidebar
# ------------------------
with st.sidebar:
    st.header("⚙️ Configuration")

    # Use environment variable if available (for Docker), otherwise default to localhost
    default_api_url = os.getenv("API_URL", "http://localhost:8000")
    api_url = st.text_input(
        "FastAPI Server URL",
        value=default_api_url,
        help="URL of the FastAPI backend server (e.g. http://localhost:8000)"
    )

    st.divider()
    st.subheader("💡 Example Questions")
    for q in EXAMPLE_QUESTIONS:
        st.write(f"- {q}")

    st.divider()
    st.markdown(
        """
        **How it works:**
        1. Ask a question in natural language  
        2. AI generates a SQL query  
        3. Query is executed on Fabric  
        4. Results are shown in the chat + table
        """
    )

# ------------------------
# Title (centered like ChatGPT)
# ------------------------
st.markdown(
    "<div class='app-title'>Fabric SQL Query Assistant</div>",
    unsafe_allow_html=True,
)
st.markdown(
    "<div class='app-subtitle'>How can I help you today?</div>",
    unsafe_allow_html=True,
)

# ------------------------
# Session state for chat
# ------------------------
if "chat_history" not in st.session_state:
    # Each item: {"sender": "You"/"Bot", "message": str}
    st.session_state.chat_history = []

# # Optional: keep track of last SQL / results for this session
# if "last_sql" not in st.session_state:
#     st.session_state.last_sql = ""
# if "last_result_df" not in st.session_state:
#     st.session_state.last_result_df = None
# if "last_error" not in st.session_state:
#     st.session_state.last_error = None

# ------------------------
# Chat history display
# ------------------------
chat_container = st.container()

with chat_container:
    for msg in st.session_state.chat_history:
        sender = msg["sender"]
        message = msg["message"]

        if sender == "You":
            # Right-aligned user bubble (green like ChatGPT user messages)
            st.markdown(
                f"""
                <div style='text-align:right; margin:4px 0;'>
                    <span style='display:inline-block; background:#19c37d; color:#ffffff;
                                 border-radius:18px; padding:10px 14px; font-size:0.95rem; 
                                 line-height:1.5; max-width:85%;'>
                        {message}
                    </span>
                </div>
                """,
                unsafe_allow_html=True
            )
        else:
            # Left-aligned bot bubble (light card like ChatGPT assistant)
            st.markdown(
                f"""
                <div style='text-align:left; margin:4px 0;'>
                    <span style='display:inline-block; background:#ffffff; color:#0d0d0d;
                                 padding:10px 14px; border-radius:12px; max-width:85%;
                                 border:1px solid #e5e5e5;'>
                        {message}
                    </span>
                </div>
                """,
                unsafe_allow_html=True
            )

# ------------------------
# ------------------------
# ------------------------
# Latest SQL & Results (below chat) — persistent chart rendering
# ------------------------
sql_and_results_container = st.container()
with sql_and_results_container:
    # Latest SQL
    if st.session_state.last_sql:
        with st.expander("📝 Latest Generated SQL", expanded=True):
            st.code(st.session_state.last_sql, language="sql")

    # Latest results table (persisted)
    if st.session_state.last_result_df is not None:
        with st.expander("📊 Latest Query Results", expanded=True):
            st.dataframe(st.session_state.last_result_df, use_container_width=True)

    # Suggested visualization: only create the expander when we have a chart to show
    if st.session_state.get("show_chart", False):
        # create expander only when show_chart True so no header appears before first query
        with st.expander("📈 Suggested Visualization", expanded=True):
            chart_holder = st.empty()
            try:
                if st.session_state.last_result_df is not None:
                    render_auto_chart(st.session_state.last_result_df, chart_holder)
                else:
                    chart_holder.markdown("<i>No chart available.</i>", unsafe_allow_html=True)
            except Exception as ex:
                chart_holder.markdown(f"<i>Error rendering chart from persisted result: {ex}</i>", unsafe_allow_html=True)

    # Last error
    if st.session_state.last_error:
        st.error(f"Last error: {st.session_state.last_error}")


# ------------------------
# Chat input
# ------------------------
prompt = st.chat_input("Ask Fabric SQL Assistant...")

# ------------------------
# Handle new prompt
# ------------------------
if prompt:
    # Add user message to history
    st.session_state.chat_history.append({"sender": "You", "message": prompt})
    # Reset session state for new query
    st.session_state.last_sql = ""
    st.session_state.last_result_df = None
    st.session_state.last_error = None
    st.session_state.show_chart = False

    # Placeholders for current bot turn
    bot_placeholder = chat_container.empty()  # for streaming bot text bubble
    streamed_markdown = ""  # narrative message for the bot

    # Also prepare placeholders for SQL & results (overwriting 'latest' view)
    with sql_and_results_container:
        sql_expander = st.expander("📝 Latest Generated SQL", expanded=True)
        sql_placeholder = sql_expander.empty()

        results_expander = st.expander("📊 Latest Query Results", expanded=True)
        results_placeholder = results_expander.empty()

        chart_expander = st.expander("📈 Suggested Visualization", expanded=bool(st.session_state.get("show_chart", False)))
        chart_placeholder = chart_expander.empty()

        status_placeholder = st.empty()

    # Call FastAPI non-streaming endpoint
    try:
        logger.info(f"Sending request to API: {api_url}/query")
        with st.spinner("Processing..."):
            response = requests.post(
                f"{api_url}/query",
                json={"user_input": prompt, "context": ""},
                timeout=120
            )
            logger.info(f"Received response with status code: {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                stages = data.get("stages", {})
                sql_gen = stages.get("sql_generation", {})
                sql_exec = stages.get("sql_execution", {})

                # SQL Generation
                final_sql = sql_gen.get("sql_query", "")
                st.session_state.last_sql = final_sql
                sql_placeholder.code(final_sql, language="sql")

                # SQL Execution
                result = sql_exec.get("result", [])
                # Case 1: list of records -> DataFrame
                if isinstance(result, list) and len(result) > 0:
                    df = pd.DataFrame(result)
                    st.session_state.last_result_df = df
                    results_placeholder.dataframe(df, use_container_width=True)
                    st.session_state["show_chart"] = True
                # Case 2: empty list -> no rows
                elif isinstance(result, list) and len(result) == 0:
                    st.session_state.last_result_df = None
                    results_placeholder.info("Query ran successfully but returned no rows.")
                    st.session_state["show_chart"] = False
                # Case 3: dict or anything else -> show as JSON
                else:
                    st.session_state.last_result_df = None
                    results_placeholder.json(result)
                    st.session_state["show_chart"] = False

                # Add final bot message to history
                st.session_state.chat_history.append(
                    {"sender": "Bot", "message": "Query completed successfully."}
                )

            else:
                # Non-200 status code
                error_msg = f"API Error: {response.status_code} - {response.text}"
                logger.error(error_msg)
                st.session_state.last_error = error_msg
                st.session_state.chat_history.append(
                    {"sender": "Bot", "message": f"❌ {error_msg}"}
                )

    except requests.exceptions.RequestException as e:
        error_msg = f"Connection Error: {str(e)}"
        logger.error(error_msg, exc_info=True)
        st.session_state.last_error = error_msg
        st.session_state.chat_history.append(
            {"sender": "Bot", "message": f"❌ {error_msg}<br>Make sure the FastAPI server is running at the specified URL."}
        )

    # Rerun to render updated history cleanly
    st.rerun()
