"""Deterministic provider wire fixtures served through the official SDKs."""
import asyncio
import json
from collections.abc import AsyncIterator

import httpx

from .core import estimate_openai_prompt, openai_encoder


class FixtureStream(httpx.AsyncByteStream):
    def __init__(self, frames: list[str]):
        self.frames = frames

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for frame in self.frames:
            await asyncio.sleep(0.16)
            yield frame.encode()


def openai_frames(model: str, prompt: str, parts: list[str]) -> list[str]:
    usage = {
        "prompt_tokens": estimate_openai_prompt(prompt),
        "completion_tokens": len(openai_encoder().encode_ordinary("".join(parts))),
    }
    usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]

    def frame(choices, counts=None):
        return "data: " + json.dumps({
            "id": "fixture", "object": "chat.completion.chunk", "created": 0,
            "model": model, "choices": choices, "usage": counts,
        }) + "\n\n"

    def choice(delta, reason=None):
        return [{"index": 0, "delta": delta, "finish_reason": reason}]

    return [
        frame(choice({"role": "assistant", "content": None})),
        *(frame(choice({"content": part})) for part in parts),
        frame(choice({}, "stop")), frame([], usage), "data: [DONE]\n\n",
    ]


def anthropic_frames(model: str, prompt: str, parts: list[str]) -> list[str]:
    def frame(kind, **payload):
        return f"event: {kind}\ndata: " + json.dumps({"type": kind, **payload}) + "\n\n"

    return [
        frame("message_start", message={
            "id": "fixture", "type": "message", "role": "assistant", "model": model,
            "content": [], "stop_reason": None, "stop_sequence": None,
            "usage": {"input_tokens": len(openai_encoder().encode_ordinary(prompt)) + 5, "output_tokens": 1},
        }),
        frame("content_block_start", index=0, content_block={"type": "text", "text": ""}),
        *(frame("content_block_delta", index=0, delta={"type": "text_delta", "text": part}) for part in parts),
        frame("content_block_stop", index=0),
        frame("message_delta", delta={"stop_reason": "end_turn", "stop_sequence": None},
              usage={"output_tokens": len(openai_encoder().encode_ordinary("".join(parts)))}),
        frame("message_stop"),
    ]


async def fixture_response(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    prompt, model = body["messages"][0]["content"], body["model"]
    if model.startswith("gpt-"):
        frames = openai_frames(model, prompt, [
            "This is a simulated OpenAI response. ", "The SDK receives separate text events ",
            "and a final usage event. ", "The gateway sends each update to the browser as it arrives.",
        ])
    else:
        frames = anthropic_frames(model, prompt, [
            "This is a simulated Anthropic response. ", "Claude's fixture sends a message start, ",
            "then content deltas, ", "and a cumulative usage update before the message stops.",
        ])
    return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=FixtureStream(frames))
