"""LLM abstraction: TransformersLLM and FakeLLM, selected via FAKE_LLM env var."""
from __future__ import annotations

import os
import time
from typing import Iterator, Optional

FAKE_RESPONSE = (
    "[FakeLLM] Based on the provided notes, here is a deterministic placeholder answer. "
    "(Set FAKE_LLM=0 and ensure the model is loaded to get real answers.)"
)

DEFAULT_MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"

# Module-level singleton — loaded at most once per process.
_llm: Optional["TransformersLLM"] = None


class FakeLLM:
    """Deterministic stand-in that never calls a real LLM."""

    def complete(self, prompt: str) -> str:  # noqa: ARG002
        return FAKE_RESPONSE

    def complete_stream(self, prompt: str) -> Iterator[str]:  # noqa: ARG002
        """Yield the canned response in ~3-word chunks to simulate streaming."""
        words = FAKE_RESPONSE.split()
        chunk_size = 3
        for i in range(0, len(words), chunk_size):
            chunk = " ".join(words[i : i + chunk_size])
            # Add a trailing space between chunks except for the last one
            if i + chunk_size < len(words):
                chunk += " "
            yield chunk
            time.sleep(0.05)


class TransformersLLM:
    """Local inference via HuggingFace transformers.

    Model is configured via the ``LLM_MODEL_ID`` env var (default:
    ``Qwen/Qwen2.5-1.5B-Instruct``).

    The first instantiation downloads and caches the model weights in
    ``~/.cache/huggingface/`` (one-time ~3 GB download for the default).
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
                temperature=0.3,
                top_p=0.95,
                pad_token_id=self._tokenizer.eos_token_id,
            )

        # Slice off the prompt tokens; decode only the generated part.
        new_tokens = output_ids[0][input_length:]
        return self._tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

    def complete_stream(self, prompt: str) -> Iterator[str]:
        """Stream tokens via TextIteratorStreamer running generate in a Thread."""
        from threading import Thread  # noqa: PLC0415
        from transformers import TextIteratorStreamer  # noqa: PLC0415

        messages = [{"role": "user", "content": prompt}]
        prompt_text = self._tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self._tokenizer(prompt_text, return_tensors="pt")
        streamer = TextIteratorStreamer(
            self._tokenizer, skip_prompt=True, skip_special_tokens=True
        )
        generation_kwargs = dict(
            **inputs,
            max_new_tokens=200,
            do_sample=True,
            temperature=0.3,
            top_p=0.95,
            pad_token_id=self._tokenizer.eos_token_id,
            streamer=streamer,
        )
        Thread(target=self._model.generate, kwargs=generation_kwargs).start()
        for text in streamer:
            if text:
                yield text


def get_llm() -> FakeLLM | TransformersLLM:
    """Return FakeLLM if FAKE_LLM=1, otherwise a cached TransformersLLM singleton."""
    global _llm

    if os.environ.get("FAKE_LLM") == "1":
        return FakeLLM()

    if _llm is None:
        _llm = TransformersLLM()

    return _llm
