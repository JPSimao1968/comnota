import os

# Force FakeLLM so tests never reach a real LLM
os.environ["FAKE_LLM"] = "1"
# Force FakeEmbedder so tests never need torch / sentence-transformers
os.environ["EMBEDDING_BACKEND"] = "fake"
