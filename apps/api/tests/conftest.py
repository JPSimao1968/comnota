import os
import pytest

# Force FakeLLM so tests never reach Ollama
os.environ["FAKE_LLM"] = "1"
