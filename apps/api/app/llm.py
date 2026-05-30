"""LLM abstraction: OllamaLLM and FakeLLM, selected via FAKE_LLM env var."""
import os

FAKE_RESPONSE = (
    "[FakeLLM] Based on the provided notes, here is a deterministic placeholder answer. "
    "(Set FAKE_LLM=0 and ensure Ollama is running to get real answers.)"
)

OLLAMA_MODEL = "llama3.2:1b"


class FakeLLM:
    """Deterministic stand-in that never calls a real LLM."""

    def complete(self, prompt: str) -> str:  # noqa: ARG002
        return FAKE_RESPONSE


class OllamaLLM:
    """Thin wrapper around the Ollama Python client."""

    def __init__(self, model: str = OLLAMA_MODEL) -> None:
        self.model = model

    def complete(self, prompt: str) -> str:
        try:
            import ollama  # local import so missing package surfaces clearly
            response = ollama.generate(model=self.model, prompt=prompt)
            return response["response"]
        except Exception as exc:
            raise RuntimeError(
                f"Ollama request failed: {exc}\n\n"
                "To fix: start Ollama with `ollama serve`, pull the model with "
                f"`ollama pull {self.model}`, or set FAKE_LLM=1 to use the stub."
            ) from exc


def get_llm() -> FakeLLM | OllamaLLM:
    """Return FakeLLM if FAKE_LLM=1, otherwise OllamaLLM."""
    if os.environ.get("FAKE_LLM") == "1":
        return FakeLLM()
    return OllamaLLM()
