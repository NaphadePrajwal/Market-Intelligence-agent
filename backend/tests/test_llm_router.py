import unittest
import os
from unittest.mock import patch, MagicMock
from app.llm.router import router, LLMRouter
from app.llm.config import LLMConfig
from app.llm.providers import GroqProvider

class TestLLMRouter(unittest.TestCase):
    def test_router_get_active_config(self):
        config = router.get_active_config("planner")
        self.assertEqual(config["agent"], "planner")
        self.assertEqual(config["provider"], "groq")
        self.assertIn("model", config)

    @patch("app.llm.providers.groq_provider.ChatGroq")
    def test_groq_health_check(self, mock_chat_groq):
        mock_instance = MagicMock()
        mock_chat_groq.return_value = mock_instance
        
        provider = GroqProvider(LLMConfig(provider="groq", model="test-model"))
        provider.api_key = "test_key"
        
        self.assertTrue(provider.health_check())
        mock_chat_groq.assert_called()

    @patch.dict(os.environ, {"GROQ_API_KEY": "mock_groq_key", "GEMINI_API_KEY": "mock_gemini_key"})
    def test_router_model_instantiation(self):
        model = router.get_model("planner")
        self.assertTrue(hasattr(model, "invoke"))
        
    @patch.dict(os.environ, {"GROQ_API_KEY": "mock_groq_key", "GEMINI_API_KEY": "mock_gemini_key"})
    def test_router_fallback(self):
        test_router = LLMRouter()
        model = test_router.get_model("researcher")
        self.assertTrue(hasattr(model, "fallbacks") or hasattr(model, "with_fallbacks"))

if __name__ == "__main__":
    unittest.main()
