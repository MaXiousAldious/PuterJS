import os
import json
import time
import uuid
import httpx
import asyncio
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Janitor AI - Puter.js Proxy", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer(auto_error=False)

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
API_KEYS = set(filter(None, os.getenv("API_KEYS", "").split(",")))
PUTER_API_URL = "https://api.puter.com/drivers/call"
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gpt-4o-mini")

# Map nama model OpenAI-style ke nama model Puter.js
MODEL_MAP = {
    # DeepSeek
    "deepseek-r1": "deepseek/deepseek-r1-0528:free",
    "deepseek-r1-free": "deepseek/deepseek-r1-0528:free",
    "deepseek-r1-paid": "deepseek/deepseek-r1-0528",
    # GPT
    "gpt-4o": "gpt-4o",
    "gpt-4o-mini": "gpt-4o-mini",
    "gpt-4-turbo": "gpt-4-turbo",
    # Claude
    "claude-3-haiku": "claude-3-haiku-20240307",
    "claude-3-sonnet": "claude-3-5-sonnet",
    # Llama
    "llama-3.1-8b": "meta-llama/llama-3.1-8b-instruct:free",
    "llama-3.3-70b": "meta-llama/llama-3.3-70b-instruct:free",
    # Gemini
    "gemini-flash": "google/gemini-2.0-flash-exp:free",
    "gemini-pro": "google/gemini-pro",
}

# ─────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────
class Message(BaseModel):
    role: str
    content: str

class ChatCompletionRequest(BaseModel):
    model: str = DEFAULT_MODEL
    messages: List[Message]
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 2048
    stream: Optional[bool] = False
    top_p: Optional[float] = 1.0
    presence_penalty: Optional[float] = 0
    frequency_penalty: Optional[float] = 0

# ─────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────
def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(security)):
    # Jika tidak ada API_KEYS yang dikonfigurasi, akses terbuka
    if not API_KEYS:
        return True
    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization header required")
    if credentials.credentials not in API_KEYS:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True

# ─────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────
def resolve_model(model_name: str) -> str:
    """Resolve model name ke format Puter.js."""
    return MODEL_MAP.get(model_name, model_name)

def build_puter_payload(model: str, messages: List[Message], stream: bool) -> dict:
    return {
        "interface": "puter-chat-completion",
        "driver": "openai-completion",
        "test_mode": False,
        "call": {
            "method": "complete",
            "args": {
                "model": model,
                "messages": [{"role": m.role, "content": m.content} for m in messages],
                "stream": stream,
            }
        }
    }

def make_openai_response(content: str, model: str, prompt_tokens: int = 0) -> dict:
    completion_tokens = len(content.split())
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:29]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "message": {
                "role": "assistant",
                "content": content
            },
            "finish_reason": "stop"
        }],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens
        }
    }

def make_stream_chunk(content: str, model: str, finish: bool = False) -> str:
    chunk = {
        "id": f"chatcmpl-{uuid.uuid4().hex[:29]}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "delta": {"content": content} if not finish else {},
            "finish_reason": "stop" if finish else None
        }]
    }
    return f"data: {json.dumps(chunk)}\n\n"

# ─────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────
@app.get("/")
async def root():
    return {"status": "ok", "message": "Janitor AI → Puter.js Proxy is running!"}

@app.get("/v1/models")
async def list_models(auth=Depends(verify_api_key)):
    models = []
    for alias, puter_model in MODEL_MAP.items():
        models.append({
            "id": alias,
            "object": "model",
            "created": 1700000000,
            "owned_by": "puter-proxy",
            "puter_model": puter_model
        })
    return {"object": "list", "data": models}

@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    auth=Depends(verify_api_key)
):
    resolved_model = resolve_model(request.model)
    payload = build_puter_payload(resolved_model, request.messages, request.stream)

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            if request.stream:
                return StreamingResponse(
                    stream_puter(client, payload, request.model),
                    media_type="text/event-stream"
                )
            else:
                response = await client.post(PUTER_API_URL, json=payload)
                response.raise_for_status()
                data = response.json()
                content = extract_content(data)
                prompt_tokens = sum(len(m.content.split()) for m in request.messages)
                return JSONResponse(make_openai_response(content, request.model, prompt_tokens))

        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Upstream error: {str(e)}")

async def stream_puter(client: httpx.AsyncClient, payload: dict, model: str):
    """Stream response dari Puter.js dalam format OpenAI SSE."""
    try:
        async with client.stream("POST", PUTER_API_URL, json=payload, timeout=120.0) as response:
            response.raise_for_status()
            buffer = ""
            async for chunk in response.aiter_text():
                buffer += chunk
                # Proses baris per baris
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    if not line or line == "data: [DONE]":
                        continue
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            text = extract_stream_content(data)
                            if text:
                                yield make_stream_chunk(text, model)
                        except json.JSONDecodeError:
                            continue
            # Kirim chunk penutup
            yield make_stream_chunk("", model, finish=True)
            yield "data: [DONE]\n\n"
    except Exception as e:
        error_chunk = {
            "error": {"message": str(e), "type": "server_error"}
        }
        yield f"data: {json.dumps(error_chunk)}\n\n"

def extract_content(data: dict) -> str:
    """Ekstrak teks dari berbagai format respons Puter.js."""
    try:
        # Format standar Puter.js
        result = data.get("result", data)
        if isinstance(result, dict):
            # OpenAI-style
            choices = result.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
            # Puter native
            msg = result.get("message", {})
            if isinstance(msg, dict):
                content = msg.get("content", "")
                if isinstance(content, list):
                    return " ".join(c.get("text", "") for c in content if c.get("type") == "text")
                return content
        return str(result)
    except Exception:
        return str(data)

def extract_stream_content(data: dict) -> str:
    """Ekstrak teks dari chunk streaming Puter.js."""
    try:
        result = data.get("result", data)
        if isinstance(result, dict):
            choices = result.get("choices", [])
            if choices:
                delta = choices[0].get("delta", {})
                return delta.get("content", "")
        return ""
    except Exception:
        return ""

# ─────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": int(time.time())}
