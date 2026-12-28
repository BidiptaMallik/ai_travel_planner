# Production features added on top of your app

Your files are unchanged. Your `graph.py`, `agents.py`, prompts and answer format are used as they are.

## What each new file adds
- `requirements-prod.txt`: the missing packages
- `prod/api.py`, `auth.py`: API around your graph, token login, rate limit, one retry
- `prod/ui.py`: your `frontend.py` behind a login
- `prod/guardrails.py`: input check (API only)
- `prod/memory.py`: chat list per user (API only)
- `prod/observability.py`: logs and optional Langfuse (API only)
- `prod/evals.py`, `tests/`, `.github/workflows/ci.yml`: checks
- `Dockerfile`, `.dockerignore`: container

## Run
1. Delete the old `prod/` folder from the earlier zip, then unzip this one into the project root.
2. In PowerShell with Python 3.13:
```
pip install -r requirements-prod.txt
python -m pytest tests -q
```
3. Add to `.env`: `API_TOKENS=your-long-random-token:bidipta`
4. UI: `streamlit run prod/ui.py`. API: `uvicorn prod.api:app`

## Limits
- Your `mcp_client.py` uses `C:\\TravelPlannerProject` paths. The app works from that folder, but Docker or another PC cannot run the flight and weather tools.
- The airport tool name has extra spaces and the revision prompt says seven days. Both are left as they are.
- Docker, PostgreSQL and real API keys are not tested.

## New in this version (`prod/features.py`)
- Limits: 15 model and 15 tool calls per chat (`MAX_MODEL_CALLS`, `MAX_TOOL_CALLS`). Reset on restart.
- Backup model: `BACKUP_MODEL`, used when the main model fails.
- Guardrails: hides keys and card numbers in model answers; blocks or cleans unsafe tool calls. Simple keyword rules.
- Long-term memory: type `remember: we are vegetarian` in a request.
- Tool choice: off by default. `AGENT_TOOLS=true` lets flight, hotel and weather agents choose tools. Their answers will change.


## Docker (screen + API + PostgreSQL)
This replaces the earlier Docker section. Install Docker Desktop, add `POSTGRES_PASSWORD=letters-and-numbers-only` to `.env`, then:
```
docker compose up --build
```
Screen: http://localhost:8501  API: http://localhost:8000/docs
`docker/links.py` makes the `C:\` paths in your code work inside the container.
The image build itself has not been tested.
