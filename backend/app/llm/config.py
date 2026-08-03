import os
from pydantic import BaseModel
from typing import Dict, Any

class LLMConfig(BaseModel):
    provider: str
    model: str
    temperature: float = 0.2
    max_tokens: int = 4096
    timeout: int = 60
    max_retries: int = 2
    streaming: bool = False

def get_routing_config(agent_name: str) -> LLMConfig:
    """
    Returns the LLM configuration for a specific agent.
    Defaults to Groq's llama-3.3-70b-versatile for all agents.
    """
    default_provider = os.getenv("DEFAULT_LLM_PROVIDER", "groq")
    default_model = os.getenv("DEFAULT_LLM_MODEL", "llama-3.3-70b-versatile")
    
    agent_configs = {
        "planner": LLMConfig(provider=default_provider, model=default_model, temperature=0.1),
        "researcher": LLMConfig(provider=default_provider, model=default_model, temperature=0.2),
        "analyst": LLMConfig(provider=default_provider, model=default_model, temperature=0.2),
        "writer": LLMConfig(provider=default_provider, model=default_model, temperature=0.5),
        "reflection": LLMConfig(provider=default_provider, model=default_model, temperature=0.1),
        "verification": LLMConfig(provider=default_provider, model=default_model, temperature=0.1, max_tokens=2048),
        "editor": LLMConfig(provider=default_provider, model=default_model, temperature=0.3),
    }
    
    return agent_configs.get(agent_name.lower(), LLMConfig(provider=default_provider, model=default_model))
