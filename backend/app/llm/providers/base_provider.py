from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from langchain_core.language_models.chat_models import BaseChatModel

class BaseProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, **kwargs) -> str:
        """Raw generation interface."""
        pass
        
    @abstractmethod
    def stream(self, prompt: str, **kwargs):
        """Streaming interface."""
        pass
        
    @abstractmethod
    def health_check(self) -> bool:
        """Check if the provider API is accessible."""
        pass
        
    @abstractmethod
    def model_name(self) -> str:
        """Get the active model name."""
        pass
        
    @abstractmethod
    def provider_name(self) -> str:
        """Get the provider name."""
        pass
        
    @abstractmethod
    def get_langchain_model(self) -> BaseChatModel:
        """Return a Langchain-compatible chat model."""
        pass
