#!/usr/bin/env python3
"""Minimal CLI client for the Ox Alpha model via the OpenRouter API.

Ox Alpha has no downloadable weights; it is served only over hosted,
OpenAI-compatible APIs. This script talks to OpenRouter using nothing but
the standard library, so there is nothing to install.

    export OPENROUTER_API_KEY=sk-or-...
    ./ox_alpha.py "explain this traceback" < traceback.txt
    ./ox_alpha.py --image screenshot.png "what is wrong with this layout?"
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request

DEFAULT_MODEL = "stealth/ox-alpha"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
CONTEXT_WINDOW = 1_048_576
MAX_OUTPUT_TOKENS = 131_072


class OxAlphaError(RuntimeError):
    pass


def data_url(path: str) -> str:
    """Inline a local image as a data: URL, the form the API expects."""
    mime, _ = mimetypes.guess_type(path)
    if mime is None or not mime.startswith("image/"):
        raise OxAlphaError(f"{path}: not a recognized image file")
    with open(path, "rb") as fh:
        payload = base64.b64encode(fh.read()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def build_messages(prompt: str, system: str | None, images: list[str]) -> list[dict]:
    messages: list[dict] = []
    if system:
        messages.append({"role": "system", "content": system})
    if images:
        content: list[dict] = [{"type": "text", "text": prompt}]
        for image in images:
            content.append({"type": "image_url", "image_url": {"url": data_url(image)}})
        messages.append({"role": "user", "content": content})
    else:
        messages.append({"role": "user", "content": prompt})
    return messages


def request(url: str, api_key: str, body: dict, stream: bool):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            # Optional OpenRouter attribution headers; harmless if unset.
            "HTTP-Referer": os.environ.get("OPENROUTER_SITE_URL", ""),
            "X-Title": os.environ.get("OPENROUTER_SITE_NAME", "ox_alpha.py"),
            "Accept": "text/event-stream" if stream else "application/json",
        },
    )
    try:
        return urllib.request.urlopen(req)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace").strip()
        raise OxAlphaError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise OxAlphaError(f"cannot reach {url}: {exc.reason}") from exc


def stream_completion(response, out) -> None:
    """Consume the SSE stream, printing deltas as they arrive."""
    for raw in response:
        line = raw.decode("utf-8", "replace").strip()
        if not line or line.startswith(":") or not line.startswith("data:"):
            continue
        chunk = line[len("data:"):].strip()
        if chunk == "[DONE]":
            break
        try:
            payload = json.loads(chunk)
        except json.JSONDecodeError:
            continue
        for choice in payload.get("choices", []):
            piece = choice.get("delta", {}).get("content")
            if piece:
                out.write(piece)
                out.flush()
    out.write("\n")


def read_prompt(args: argparse.Namespace) -> str:
    parts = []
    if args.prompt:
        parts.append(" ".join(args.prompt))
    if not sys.stdin.isatty():
        piped = sys.stdin.read().strip()
        if piped:
            parts.append(piped)
    prompt = "\n\n".join(parts).strip()
    if not prompt:
        raise OxAlphaError("no prompt given (pass it as arguments or on stdin)")
    return prompt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Query Ox Alpha through OpenRouter.",
        epilog=f"context window {CONTEXT_WINDOW} tokens, max output {MAX_OUTPUT_TOKENS} tokens",
    )
    parser.add_argument("prompt", nargs="*", help="prompt text; stdin is appended when piped")
    parser.add_argument("--model", default=os.environ.get("OX_ALPHA_MODEL", DEFAULT_MODEL))
    parser.add_argument("--base-url", default=os.environ.get("OPENROUTER_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--system", help="system prompt")
    parser.add_argument("--image", action="append", default=[], metavar="PATH",
                        help="attach a local image (repeatable)")
    parser.add_argument("--temperature", type=float)
    parser.add_argument("--max-tokens", type=int, help=f"cap on output tokens (model max {MAX_OUTPUT_TOKENS})")
    parser.add_argument("--no-stream", action="store_true", help="wait for the full response instead of streaming")
    parser.add_argument("--json", action="store_true", help="print the raw API response (implies --no-stream)")
    args = parser.parse_args(argv)

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        parser.error("OPENROUTER_API_KEY is not set; get a key at https://openrouter.ai/keys")

    stream = not (args.no_stream or args.json)
    body: dict = {
        "model": args.model,
        "messages": build_messages(read_prompt(args), args.system, args.image),
        "stream": stream,
    }
    if args.temperature is not None:
        body["temperature"] = args.temperature
    if args.max_tokens is not None:
        body["max_tokens"] = args.max_tokens

    response = request(f"{args.base_url.rstrip('/')}/chat/completions", api_key, body, stream)
    with response:
        if stream:
            stream_completion(response, sys.stdout)
            return 0
        payload = json.loads(response.read().decode("utf-8"))

    if args.json:
        json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0

    choices = payload.get("choices")
    if not choices:
        raise OxAlphaError(f"no completion in response: {json.dumps(payload)[:500]}")
    print(choices[0].get("message", {}).get("content", ""))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OxAlphaError as exc:
        print(f"ox_alpha: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
