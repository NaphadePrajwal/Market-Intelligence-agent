import logging
import os
import time
from typing import Optional, List
from langchain_core.language_models.chat_models import BaseChatModel

from app.llm.config import get_routing_config, LLMConfig
from app.llm.providers import BaseProvider, GroqProvider, GeminiProvider, OllamaProvider

logger = logging.getLogger(__name__)

class LLMRouter:
    def __init__(self):
        self.providers = {}
        
    def _create_provider(self, config: LLMConfig) -> Optional[BaseProvider]:
        provider_name = config.provider.lower()
        if provider_name == "groq":
            return GroqProvider(config)
        elif provider_name == "gemini":
            return GeminiProvider(config)
        elif provider_name == "ollama":
            return OllamaProvider(config)
        else:
            logger.error(f"Unknown provider: {provider_name}")
            return None
            
    def _get_fallback_config(self, original_config: LLMConfig) -> Optional[LLMConfig]:
        """Determine the next fallback provider/model."""
        if original_config.provider == "groq":
            if original_config.model == "llama-3.3-70b-versatile":
                # Fallback to smaller groq model
                return LLMConfig(
                    provider="groq",
                    model="llama-3.1-8b-instant",
                    temperature=original_config.temperature,
                    max_tokens=original_config.max_tokens
                )
            elif os.getenv("GEMINI_API_KEY"):
                # Fallback to gemini
                return LLMConfig(
                    provider="gemini",
                    model="gemini-1.5-flash",
                    temperature=original_config.temperature,
                    max_tokens=original_config.max_tokens
                )
            elif os.getenv("OLLAMA_BASE_URL"):
                # Fallback to ollama
                return LLMConfig(
                    provider="ollama",
                    model="llama3",
                    temperature=original_config.temperature,
                    max_tokens=original_config.max_tokens
                )
        return None

    def get_model(self, agent_name: str) -> BaseChatModel:
        """
        Returns a LangChain BaseChatModel for the specified agent.
        Includes built-in LangChain fallback mechanisms.
        """
        config = get_routing_config(agent_name)
        primary_provider = self._create_provider(config)
        
        if not primary_provider:
            raise ValueError(f"Failed to initialize primary provider for agent: {agent_name}")
            
        primary_model = primary_provider.get_langchain_model()
        
        fallback_config = self._get_fallback_config(config)
        if fallback_config:
            fallback_provider = self._create_provider(fallback_config)
            if fallback_provider:
                fallback_model = fallback_provider.get_langchain_model()
                # Langchain supports `.with_fallbacks([fallback_model])`
                return primary_model.with_fallbacks([fallback_model])
                
        return primary_model
        
    def get_active_config(self, agent_name: str) -> dict:
        """Returns the metadata of the active provider/model for the agent."""
        config = get_routing_config(agent_name)
        return {
            "agent": agent_name,
            "provider": config.provider,
            "model": config.model,
            "temperature": config.temperature,
            "timestamp": time.time()
        }
        
    def generate(self, agent_name: str, prompt: str, **kwargs) -> str:
        """
        Directly generate a string response from a string prompt.
        """
        model = self.get_model(agent_name)
        return model.invoke(prompt, **kwargs).content

# Singleton router instance
router = LLMRouter()
