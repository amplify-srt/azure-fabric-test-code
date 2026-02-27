# Fabric SQL Query Assistant

A complete AI-powered SQL query generation and execution system using LangChain, OpenAI, FastAPI, and Streamlit.

## 🎯 Features

- **Natural Language to SQL**: Convert user questions to SQL queries using OpenAI GPT-4
- **LangChain Integration**: Sequential tool-based workflow for query generation and execution
- **Streaming Responses**: Real-time streaming from FastAPI to Streamlit
- **Microsoft Fabric**: Direct integration with Fabric SQL endpoint using Azure authentication
- **Interactive UI**: User-friendly Streamlit interface

## 🏗️ Architecture

```
User Input (Streamlit) 
    ↓
FastAPI Backend
    ↓
LangChain Sequence:
    1. LLM 1: Generate SQL query from natural language
    2. LLM 2 + Tool: Execute SQL on Fabric endpoint
    ↓
Streaming Response back to Streamlit
```

## 📁 Project Structure

```
.
├── app.py                  # Original SQL connection code
├── fabric_sql_tool.py      # LangChain tool for SQL execution
├── api_server.py           # FastAPI backend with streaming
├── streamlit_app.py        # Streamlit frontend
├── custom_logger.py        # Custom logger configuration
├── requirements.txt        # Python dependencies
├── Dockerfile.api          # Docker image for FastAPI
├── Dockerfile.streamlit    # Docker image for Streamlit
├── docker-compose.yml      # Docker Compose configuration
├── .dockerignore          # Docker ignore rules
├── build.sh               # Build script (Linux/Mac)
├── build.ps1              # Build script (Windows)
├── .env.example           # Environment variables template
├── .env                   # Actual environment variables (DO NOT COMMIT)
├── .gitignore            # Git ignore rules
├── logs/                  # Application logs (auto-created)
└── README.md             # This file
```

## 🚀 Setup

### Option A: Docker Deployment (Recommended)

#### Prerequisites
- Docker Desktop installed
- Docker Compose installed

#### Quick Start

1. **Ensure `.env` file has your OpenAI API key:**
```env
OPENAI_API_KEY=your_actual_openai_api_key_here
```

2. **Start all services with Docker Compose:**
```powershell
docker-compose up -d
```

3. **Access the application:**
- Streamlit UI: http://localhost:8501
- FastAPI Backend: http://localhost:8000
- API Health Check: http://localhost:8000/health

4. **View logs:**
```powershell
# View all logs
docker-compose logs -f

# View API logs only
docker-compose logs -f api

# View Streamlit logs only
docker-compose logs -f streamlit
```

5. **Stop the services:**
```powershell
docker-compose down
```

#### Build Images Separately (Optional)
```powershell
# Build both images
.\build.ps1

# Or manually
docker build -t fabric-sql-api:latest -f Dockerfile.api .
docker build -t fabric-sql-streamlit:latest -f Dockerfile.streamlit .
```

### Option B: Local Development Setup

#### Prerequisites
- Python 3.11+
- ODBC Driver 18 for SQL Server

### 1. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Edit `.env` file and add your OpenAI API key:

```env
OPENAI_API_KEY=your_actual_openai_api_key_here
```

The Azure/Fabric credentials are already populated from your original code.

### 3. Install ODBC Driver

Make sure you have **ODBC Driver 18 for SQL Server** installed on Windows.

Download from: https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server

## 🎮 Usage (Local Development)

### Start the FastAPI Backend

```powershell
python api_server.py
```

The API will start at `http://localhost:8000`

### Start the Streamlit Frontend

In a new terminal:

```powershell
streamlit run streamlit_app.py
```

The UI will open in your browser (usually `http://localhost:8501`)

### Using the Application

1. Enter your question in natural language (e.g., "Show me the top 10 households")
2. Optionally add database context (table schemas, column descriptions)
3. Click "Generate & Execute"
4. Watch as the system:
   - Generates the SQL query (streamed in real-time)
   - Executes it on your Fabric endpoint
   - Displays the results

## 🐳 Docker Architecture

The Docker setup includes:

### Services
1. **API Service** (`fabric-sql-api`)
   - FastAPI backend with LangChain
   - Exposed on port 8000
   - Health checks enabled
   - Auto-restart on failure

2. **Streamlit Service** (`fabric-sql-streamlit`)
   - Interactive web UI
   - Exposed on port 8501
   - Connects to API service via internal network
   - Auto-restart on failure

### Features
- **Isolated network**: Services communicate via `fabric-network`
- **Volume mounting**: Logs persist in `./logs` directory
- **Environment variables**: Loaded from `.env` file
- **Health monitoring**: Built-in health checks for both services
- **ODBC Driver**: Automatically installed in API container

### Docker Commands
```powershell
# Start services
docker-compose up -d

# Stop services
docker-compose down

# Rebuild and restart
docker-compose up -d --build

# View logs
docker-compose logs -f

# Restart specific service
docker-compose restart api
docker-compose restart streamlit

# Check service status
docker-compose ps

# Remove containers and volumes
docker-compose down -v
```

## 📊 Logging

All components use a centralized custom logger (`custom_logger.py`) that:
- Logs to both console and files (in `logs/` directory)
- Provides different log levels (DEBUG, INFO, WARNING, ERROR)
- Creates daily log files with timestamps
- Includes detailed error tracking with stack traces

**Log Files:**
- `logs/api_server_YYYYMMDD.log` - FastAPI backend logs
- `logs/streamlit_app_YYYYMMDD.log` - Streamlit frontend logs
- `logs/fabric_sql_tool_YYYYMMDD.log` - SQL tool execution logs

## 🔧 How It Works

### Step 1: SQL Generation
- User input + context → First LLM (GPT-4)
- LLM generates pure SQL query
- Query is streamed back to the UI

### Step 2: SQL Execution
- Generated SQL → Second LLM with `FabricSQLTool`
- LangChain agent calls the tool
- Tool authenticates with Azure and executes query
- Results streamed back

### Step 3: Display
- Results displayed as DataFrame in Streamlit
- Full streaming visibility of the process

## 🛠️ API Endpoints

### POST `/query/stream`
Streams SQL generation and execution

**Request:**
```json
{
  "user_input": "Show me all households",
  "context": "Table: dim_household with columns..."
}
```

**Response:** NDJSON stream with stages:
- `sql_generation` - SQL query being generated
- `sql_execution` - Query being executed
- `complete` - Process finished

### GET `/health`
Health check endpoint

## 🔒 Security Notes

- Never commit `.env` file to version control
- The `.gitignore` file is configured to exclude secrets
- Use Azure Key Vault for production deployments
- Rotate client secrets regularly

## 📝 Example Queries

**Simple query:**
```
User: "Show me the first 10 rows from dim_household"
```

**With context:**
```
User: "What are the top 5 households by revenue?"
Context: "dim_household table has columns: id, name, revenue, region"
```

## 🐛 Troubleshooting

**ODBC Driver Error:**
- Install ODBC Driver 18 for SQL Server
- Verify with: `odbcinst -q -d`

**OpenAI API Error:**
- Check your API key in `.env`
- Verify you have API credits

**Connection to Fabric fails:**
- Verify Azure credentials in `.env`
- Check network connectivity to Fabric endpoint

**FastAPI not found:**
- Make sure backend is running: `python api_server.py`
- Check the URL in Streamlit sidebar

## 📦 Dependencies

- **FastAPI**: Web framework for the backend API
- **Streamlit**: Frontend UI framework
- **LangChain**: Orchestration and tool framework
- **OpenAI**: LLM for query generation
- **Azure Identity**: Azure authentication
- **PyODBC**: Database connectivity

## 🤝 Contributing

Feel free to submit issues and enhancement requests!

## 📄 License

MIT License - feel free to use this code for your projects.
