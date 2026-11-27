"""LLM 调用封装：与 RAG 项目相同的解耦思路（OpenAI 兼容协议，换厂商只改 base_url）。"""
import hashlib
from openai import OpenAI
from config import DEEPSEEK_API_KEY, LLM_MODEL

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com/")
    return _client


def chat(messages: list[dict], temperature: float = 0.3) -> str:
    resp = get_client().chat.completions.create(model=LLM_MODEL, messages=messages, temperature=temperature)
    return resp.choices[0].message.content
