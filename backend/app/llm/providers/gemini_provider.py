import os
from typing import Any
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.language_models.chat_models import BaseChatModel
from app.llm.providers.base_provider import BaseProvider
from app.llm.config import LLMConfig
import logging

logger = logging.getLogger(__name__)

class GeminiProvider(BaseProvider):
    def __init__(self, config: LLMConfig):
        self.config = config
        self.api_key = os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            logger.warning("GEMINI_API_KEY is missing!")
            
    def get_langchain_model(self) -> BaseChatModel:
        return ChatGoogleGenerativeAI(
            model=self.config.model,
            temperature=self.config.temperature,
            max_output_tokens=self.config.max_tokens,
            max_retries=self.config.max_retries,
            timeout=self.config.timeout,
            google_api_key=self.api_key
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
            model = ChatGoogleGenerativeAI(model="gemini-1.5-flash", max_retries=1, timeout=10)
            model.invoke("Hello")
            return True
        except Exception as e:
            logger.error(f"Gemini health check failed: {e}")
            return False
            
    def model_name(self) -> str:
        return self.config.model
        
    def provider_name(self) -> str:
        return "gemini"
