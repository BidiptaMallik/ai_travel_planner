# NEXUS AI – Multi-Agent Travel Planner

NEXUS AI is an **AI-powered multi-agent travel planning application** designed to generate personalized travel itineraries through collaborative AI agents. Built using **LangGraph, LangChain, Groq LLMs, and Model Context Protocol (MCP)**, the system coordinates specialized agents to research travel information, estimate budgets, analyze weather conditions, and generate structured day-by-day travel plans.

Unlike a traditional chatbot, NEXUS AI uses a **Supervisor-based multi-agent architecture** in which individual agents handle specific responsibilities and contribute their results to a shared workflow.

The application also incorporates **human-in-the-loop approval** and **PostgreSQL-based checkpoint persistence**, allowing users to review generated itineraries, provide feedback, and resume workflows using saved conversation state.

## Demo

<!-- Add your project demo video or screenshots here -->

## Features

- **Supervisor Agent:** Analyzes user requests, identifies travel requirements, and coordinates the execution of specialized agents.
- **Flight Agent:** Uses the AviationStack MCP integration to retrieve aviation reference information, including airports and airlines.
- **Hotel Agent:** Uses Tavily-powered web search through MCP to research accommodation options.
- **Weather Agent:** Retrieves weather information and forecasts for the requested destination through a custom Weather MCP server.
- **Budget Agent:** Estimates travel expenses using the available travel information and user-provided budget constraints.
- **Itinerary Agent:** Combines specialist-agent outputs to generate a structured, personalized day-by-day itinerary.
- **Human-in-the-Loop Approval:** Allows users to review the generated itinerary and approve it or request modifications.
- **Final Response Agent:** Prepares the final travel plan or incorporates user feedback into a revised itinerary.
- **Persistent Workflow Memory:** Uses PostgreSQL checkpointing to save workflow states and support continuation of previous conversations.
- **Saved Chats:** Lists previous trips in the sidebar and reopens them from their checkpoints.
- **Long-Term Preferences:** Include `remember: we are vegetarian` in a request and later trips use it.
- **Token Login:** Protects the app when started through `prod/ui.py`.
- **Safety Limits:** Model and tool call limits, a configurable backup model, and rule-based checks that hide secrets and block unsafe tool calls.
- **REST API:** FastAPI service with token login, rate limiting, input checks and one retry.
- **Docker and CI:** Docker Compose setup with PostgreSQL, and a GitHub Actions workflow that runs tests and builds the image.
- **Observability and Evals:** Logging, optional Langfuse tracing on the API, and basic golden-question evals.
- **Interactive Streamlit Interface:** Provides a user-friendly interface for submitting travel requests and reviewing generated plans.

## Architecture

NEXUS AI follows a Supervisor-based multi-agent architecture powered by LangGraph.

### Workflow

1. **User Input:** The user submits a travel request through the Streamlit interface, including destination, duration, budget, and other preferences.
2. **Supervisor Agent:** Analyzes the request and determines which specialized agents should be executed.
3. **Specialist Agents:** Flight, Hotel, Weather, and Budget agents independently process their assigned tasks using connected MCP tools and LLM capabilities.
4. **Itinerary Agent:** Collects the available specialist results and generates a detailed travel itinerary.
5. **Human Approval:** The workflow pauses to allow the user to review the itinerary and approve it or provide feedback.
6. **Final Response Agent:** Produces the approved itinerary or generates a revised response based on the user's feedback.
7. **PostgreSQL Checkpointer:** Persists workflow checkpoints so the application can resume previous executions using the same thread ID.

### Architecture Overview

```mermaid
flowchart TD
    A[User Input - Streamlit] --> B[Supervisor Agent]

    B --> C[Flight Agent]
    B --> D[Hotel Agent]
    B --> E[Weather Agent]
    B --> F[Budget Agent]

    C --> G[AviationStack MCP]
    D --> H[Tavily MCP]
    E --> I[Weather MCP]

    C --> J[Shared LangGraph State]
    D --> J
    E --> J
    F --> J

    J --> K[Itinerary Agent]
    K --> L[Human Approval]

    L -->|Approved| M[Final Response Agent]
    L -->|Feedback| R[Revise Itinerary]
    R --> L

    M --> N[Final Travel Plan]
    N --> O[Streamlit Output]

    P[(PostgreSQL Checkpointer)] <--> J
```

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| LLM | Groq API |
| LLM Model | openai/gpt-oss-20b (configurable) |
| Agent Orchestration | LangGraph |
| LLM Framework | LangChain |
| Tool Integration | Model Context Protocol (MCP) |
| Flight Data | AviationStack API through AviationStack MCP |
| Web Research | Tavily MCP |
| Weather Information | Custom Weather MCP Server |
| Database | PostgreSQL |
| Workflow Persistence | LangGraph PostgreSQL Checkpointer |
| Frontend | Streamlit |
| API | FastAPI |
| Containers | Docker, Docker Compose |
| CI | GitHub Actions |
| Tracing | Langfuse (optional) |
| Environment Management | Python Virtual Environment |
| Version Control | Git and GitHub |

## Multi-Agent System

### 1. Supervisor Agent

Acts as the central coordinator of the application.

- Understands the user's travel requirements.
- Identifies the tasks required to generate the travel plan.
- Routes tasks to appropriate specialist agents.
- Coordinates the multi-agent execution workflow.

### 2. Flight Agent

Handles aviation-related information using the AviationStack MCP integration.

- Retrieves airport reference information.
- Retrieves airline reference information.
- Uses aviation data to support flight-related travel guidance.

**Note:** The current integration does not establish confirmed ticket availability, live fares, or booking functionality.

### 3. Hotel Agent

Researches accommodation options using Tavily-powered web search.

- Searches for hotels and accommodation options.
- Collects relevant information about available stays.
- Provides accommodation research to the itinerary and budget workflow.

### 4. Weather Agent

Uses a custom Weather MCP server to retrieve destination weather information.

- Retrieves current weather information.
- Requests weather forecasts.
- Provides weather context for travel planning.

### 5. Budget Agent

Estimates travel expenses based on the available information.

- Considers user-provided budget constraints.
- Evaluates estimated travel and accommodation expenses.
- Helps organize travel costs into a budget-oriented plan.

### 6. Itinerary Agent

Generates the main travel itinerary.

- Combines outputs from specialist agents.
- Organizes activities into a day-by-day schedule.
- Incorporates accommodation, weather, travel, and budget information where available.
- Generates a structured Markdown travel plan.

### 7. Human Approval Agent

Implements a human-in-the-loop mechanism using LangGraph's `interrupt()` functionality.

- Pauses the workflow for user review.
- Accepts approval or modification feedback.
- Allows the graph to resume using the saved workflow state.

### 8. Final Response Agent

Handles the final stage of itinerary generation.

- Returns the approved itinerary.
- Processes user feedback when revisions are requested.
- Prepares the final response for display in Streamlit.

## Model Context Protocol (MCP) Integrations

NEXUS AI uses MCP to connect its agents with external data sources and tools.

| MCP Integration | Purpose |
|---|---|
| AviationStack MCP | Provides aviation reference information such as airports and airlines. |
| Tavily MCP | Enables web-based hotel and accommodation research. |
| Custom Weather MCP | Provides current weather and forecast tool access. |

The MCP client communicates with the respective MCP servers, invokes their available tools, and passes the returned information to the relevant agents.

**AviationStack MCP attribution:** The aviation MCP server is an external open-source project integrated into NEXUS AI, not an independently developed server.

Original repository: [Pradumnasaraf/aviationstack-mcp](https://github.com/Pradumnasaraf/aviationstack-mcp)

## PostgreSQL Workflow Persistence

NEXUS AI uses PostgreSQL with the LangGraph PostgreSQL Checkpointer to maintain persistent workflow state.

The checkpointer stores execution snapshots containing information such as:

- User queries and conversation state.
- Agent-generated results.
- Workflow execution progress.
- State updates and checkpoint metadata.

Each conversation is associated with a thread ID, allowing LangGraph to retrieve its previous checkpoint and resume the corresponding workflow.

This supports persistent conversations and interruption/resumption without treating PostgreSQL as a model-training database.

## Project Structure

```text
NEXUS-AI/
│
├── frontend.py
│
├── graph.py
├── agents.py
├── state.py
├── config.py
├── mcp_client.py
├── weather_mcp_server.py
│
├── aviationstack-mcp/
├── prod/                  # login, API, limits, guardrails, memory, evals
├── tests/
├── docker/
├── .github/workflows/ci.yml
├── Dockerfile
├── docker-compose.yml
│
├── requirements.txt
├── requirements-prod.txt
├── .env
├── .gitignore
│
└── README.md
```

| File / Directory | Responsibility |
|---|---|
| `frontend.py` | Streamlit user interface. |
| `graph.py` | Defines the LangGraph workflow, nodes, and routing. |
| `agents.py` | Implements the Supervisor and specialized agents. |
| `state.py` | Defines the shared state used throughout the workflow. |
| `config.py` | Loads environment variables and configures the Groq LLM. |
| `mcp_client.py` | Handles communication with connected MCP servers and tool execution. |
| `weather_mcp_server.py` | Implements the custom weather MCP server. |
| `aviationstack-mcp/` | External AviationStack MCP server repository integrated into the application. |
| `requirements.txt` | Python project dependencies. |

## Prerequisites

- Python 3.13 or newer.
- Docker Desktop (only for the Docker setup).
- PostgreSQL database.
- Groq API key.
- Tavily API key.
- AviationStack API key.
- OpenWeather API key.
- Git installed on your system.

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/BidiptaMallik/ai_travel_planner.git

cd ai_travel_planner
```

### 2. Create a virtual environment

Windows:

```powershell
python -m venv langgraph_env2

.\langgraph_env2\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements-prod.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root directory.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
BACKUP_MODEL=openai/gpt-oss-120b

API_TOKENS=your_long_random_token:your_name
POSTGRES_PASSWORD=letters_and_numbers_for_docker

TAVILY_API_KEY=your_tavily_api_key

AVIATIONSTACK_API_KEY=your_aviationstack_api_key

OPENWEATHER_API_KEY=your_openweather_api_key

DATABASE_URL=your_postgresql_connection_string
```

Replace the placeholders with your actual credentials.

Never upload your `.env` file or expose API keys in your GitHub repository.

### 5. Configure PostgreSQL

Create a PostgreSQL database for the application.

Configure the database connection string in the `.env` file.

The application uses the LangGraph PostgreSQL Checkpointer to store workflow checkpoints and conversation state.

Ensure that PostgreSQL is running and that the database is accessible before starting the application.

### 6. Configure MCP integrations

NEXUS AI connects to the AviationStack, Tavily, and custom Weather MCP servers through the MCP client.

Make sure the required API keys are configured and the MCP server launch commands and paths in `mcp_client.py` match your local environment.

The AviationStack MCP repository is included as an external integration. Refer to its original documentation for its installation and configuration requirements.

## Running the Application

With the virtual environment activated:

```bash
python -m streamlit run prod/ui.py          # app with login
python -m uvicorn prod.api:app              # API, docs at /docs
python -m pytest tests -q                   # tests
python -m prod.evals                        # evals (uses real API keys)
```

With Docker (app on port 8501, API on port 8000):

```bash
docker compose up --build
```

## Current Limitations

- Flight data is limited to airport and airline reference information.
- Guardrails are keyword and pattern rules.
- Saved chats are grouped by the User ID typed in the sidebar, not by the login.
- The setup is for local use and has no HTTPS.

## Future Improvements

- Integrate live flight schedules, availability, and fare comparison.
- Improve weather tool reliability and forecast handling.
- Add more accurate hotel pricing and availability integrations.
- Tie saved chats to the logged-in user.
- Add a trace panel and stronger evals.
- Introduce feedback-based evaluation and adaptive itinerary refinement.
- Add additional travel data providers and MCP integrations.
- Improve budget estimation using real-time pricing information.

## Project Repository

GitHub: [BidiptaMallik/ai_travel_planner](https://github.com/BidiptaMallik/ai_travel_planner)

## Acknowledgements

- [LangGraph](https://github.com/langchain-ai/langgraph)
- [LangChain](https://github.com/langchain-ai/langchain)
- [Groq](https://groq.com/)
- [Model Context Protocol](https://modelcontextprotocol.io/)
- [AviationStack](https://aviationstack.com/)
- [Tavily](https://tavily.com/)
- [PostgreSQL](https://www.postgresql.org/)
- [Streamlit](https://streamlit.io/)