import os
from typing import Any
from langchain_community.chat_models import ChatOllama
from langchain_core.language_models.chat_models import BaseChatModel
from app.llm.providers.base_provider import BaseProvider
from app.llm.config import LLMConfig
import logging

logger = logging.getLogger(__name__)

class OllamaProvider(BaseProvider):
    def __init__(self, config: LLMConfig):
        self.config = config
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            
    def get_langchain_model(self) -> BaseChatModel:
        return ChatOllama(
            model=self.config.model,
            temperature=self.config.temperature,
            base_url=self.base_url,
            num_predict=self.config.max_tokens,
            timeout=self.config.timeout
        )
        
    def generate(self, prompt: str, **kwargs) -> str:
        model = self.get_langchain_model()
        return model.invoke(prompt, **kwargs).content
        
    def stream(self, prompt: str, **kwargs):
        model = self.get_langchain_model()
        for chunk in model.stream(prompt, **kwargs):
            yield chunk.content
            
    def health_check(self) -> bool:
        try:
            model = ChatOllama(model="llama3", base_url=self.base_url, timeout=5)
            model.invoke("Hello")
            return True
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False
            
    def model_name(self) -> str:
        return self.config.model
        
    def provider_name(self) -> str:
        return "ollama"
