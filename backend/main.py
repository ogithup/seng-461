"""ASGI entry point. From the repository root:

    uvicorn backend.main:app --reload

Sprint 2 uses the fake agent with SQLite storage (DATABASE_PATH) and mock execution. To integrate a real
module, pass it to build_services (see backend/api/services/container.py).
"""
from backend.api.app import create_app
from backend.api.dotenv import load_dotenv

load_dotenv()  # optional <repo>/.env (git-ignored), e.g. LLM_PROVIDER and ANTHROPIC_API_KEY
app = create_app()
