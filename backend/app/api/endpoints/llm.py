from fastapi import APIRouter
from typing import Dict, Any

from app.llm.config import get_routing_config
from app.llm.router import router as llm_router

router = APIRouter()

@router.get("/providers")
async def get_active_providers() -> Dict[str, Any]:
    """Returns the current LLM configuration for all agents."""
    agents = ["planner", "researcher", "analyst", "writer", "reflection", "verification", "editor"]
    configs = {agent: get_routing_config(agent).model_dump() for agent in agents}
    return {"status": "ok", "configs": configs}

@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """Tests the health of all configured primary providers."""
    # This is a lightweight check.
    groq_health = True
    try:
        from app.llm.providers.groq_provider import GroqProvider
        from app.llm.config import LLMConfig
        groq_provider = GroqProvider(LLMConfig(provider="groq", model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")))
        groq_health = groq_provider.health_check()
    except Exception:
        groq_health = False
        
    return {
        "status": "ok" if groq_health else "degraded",
        "providers": {
            "groq": "healthy" if groq_health else "unhealthy"
        }
    }
