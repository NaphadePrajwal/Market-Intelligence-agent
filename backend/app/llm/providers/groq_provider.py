import os
from typing import Any
from langchain_groq import ChatGroq
from langchain_core.language_models.chat_models import BaseChatModel
from app.llm.providers.base_provider import BaseProvider
from app.llm.config import LLMConfig
import logging

logger = logging.getLogger(__name__)

class GroqProvider(BaseProvider):
    def __init__(self, config: LLMConfig):
        self.config = config
        self.api_key = os.getenv("GROQ_API_KEY")
        if not self.api_key:
            logger.warning("GROQ_API_KEY is missing!")
            
    def get_langchain_model(self) -> BaseChatModel:
        return ChatGroq(
            model_name=self.config.model,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            max_retries=self.config.max_retries,
            timeout=self.config.timeout,
            groq_api_key=self.api_key
        )
        
    def generate(self, prompt: str, **kwargs) -> str:
        model = self.get_langchain_model()
        return model.invoke(prompt, **kwargs).content
        
    def stream(self, prompt: str, **kwargs):
        model = self.get_langchain_model()
        for chunk in model.stream(prompt, **kwargs):
            yield chunk.content
            
    def health_check(self) -> bool:
        if not self.api_key:
            return False
        try:
            model = ChatGroq(model_name="llama-3.1-8b-instant", max_retries=1, timeout=10)
            model.invoke("Hello")
            return True
        except Exception as e:
            logger.error(f"Groq health check failed: {e}")
            return False
            
    def model_name(self) -> str:
        return self.config.model
        
    def provider_name(self) -> str:
        return "groq"
