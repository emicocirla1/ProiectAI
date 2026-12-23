"""Runs on the internet. Holds the secret API key. Users never see this file."""
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

API_KEY = os.environ["API_KEY"].strip()
URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-20b"
PER_USER_PER_HOUR = 30
hits = defaultdict(list)   # resets when the server restarts
app = FastAPI()


class Message(BaseModel):
    role: Literal["user", "assistant"]   # users can't inject system prompts
    content: str = Field(max_length=4000)


class Chat(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=20)


@app.post("/chat")
def chat(body: Chat, request: Request):
    ip = request.headers.get("x-forwarded-for", request.client.host).split(",")[0]
    now = time.time()
    hits[ip] = [t for t in hits[ip] if now - t < 3600]
    if len(hits[ip]) >= PER_USER_PER_HOUR:
        raise HTTPException(429, "Hourly limit reached. Try again later.")
    hits[ip].append(now)

    # Keep only the newest messages, to save tokens
    history, size = [], 0
    for m in reversed(body.messages):
        size += len(m.content)
        if history and size > 8000:
            break
        history.insert(0, m.model_dump())

    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": "You are a helpful assistant. Answer in plain text."}] + history,
        "max_completion_tokens": 1000,
        "reasoning_effort": "low",
    }
    groq_request = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "MyAIChat/1.0",
        },
    )
    try:
        with urllib.request.urlopen(groq_request, timeout=60) as response:
            reply = json.load(response)["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as error:
        print(error.code, error.read().decode(errors="replace"))
        raise HTTPException(503, f"AI service error {error.code}. Try again in a minute.")
    except Exception as error:
        print(error)
        raise HTTPException(503, "Couldn't reach the AI service. Try again.")
    return {"reply": reply or "(no answer, try again)"}
