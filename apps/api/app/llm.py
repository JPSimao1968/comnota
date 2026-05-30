"""LLM abstraction: TransformersLLM and FakeLLM, selected via FAKE_LLM env var."""
from __future__ import annotations

import os
from typing import Optional

FAKE_RESPONSE = (
    "[FakeLLM] Based on the provided notes, here is a deterministic placeholder answer. "
    "(Set FAKE_LLM=0 and ensure the model is loaded to get real answers.)"
)

DEFAULT_MODEL_ID = "HuggingFaceTB/SmolLM2-360M-Instruct"

# Module-level singleton — loaded at most once per process.
_llm: Optional["TransformersLLM"] = None


class FakeLLM:
    """Deterministic stand-in that never calls a real LLM."""

    def complete(self, prompt: str) -> str:  # noqa: ARG002
        return FAKE_RESPONSE


class TransformersLLM:
    """Local inference via HuggingFace transformers.

    Model is configured via the ``LLM_MODEL_ID`` env var (default:
    ``HuggingFaceTB/SmolLM2-360M-Instruct``).

    The first instantiation downloads and caches the model weights in
    ``~/.cache/huggingface/`` (one-time ~700 MB download for the default).
    Subsequent instantiations re-use the cache.
    """

    def __init__(self) -> None:
        from transformers import AutoTokenizer, AutoModelForCausalLM  # noqa: PLC0415

        model_id = os.environ.get("LLM_MODEL_ID", DEFAULT_MODEL_ID)
        self._model_id = model_id
        self._tokenizer = AutoTokenizer.from_pretrained(model_id)
        self._model = AutoModelForCausalLM.from_pretrained(model_id)
        self._model.eval()

    def complete(self, prompt: str) -> str:
        """Run a single-turn chat completion.

        The entire *prompt* is treated as one user message so that the
        tokenizer's chat template is applied correctly.  We decode only
        the newly generated tokens (input length is sliced off).
        """
        import torch  # noqa: PLC0415

        messages = [{"role": "user", "content": prompt}]
        prompt_text = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = self._tokenizer(prompt_text, return_tensors="pt")
        input_length = inputs["input_ids"].shape[1]

        with torch.no_grad():
            output_ids = self._model.generate(
                **inputs,
                max_new_tokens=200,
                do_sample=True,
                temperature=0.7,
                top_p=0.9,
                pad_token_id=self._tokenizer.eos_token_id,
            )

        # Slice off the prompt tokens; decode only the generated part.
        new_tokens = output_ids[0][input_length:]
        return self._tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


def get_llm() -> FakeLLM | TransformersLLM:
    """Return FakeLLM if FAKE_LLM=1, otherwise a cached TransformersLLM singleton."""
    global _llm

    if os.environ.get("FAKE_LLM") == "1":
        return FakeLLM()

    if _llm is None:
        _llm = TransformersLLM()

    return _llm
