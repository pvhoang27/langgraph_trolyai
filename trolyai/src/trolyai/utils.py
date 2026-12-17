"""Hàm tiện ích dùng chung."""

import re
from functools import cache

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_openai import ChatOpenAI


@cache
def lay_llm(model: str, base_url: str, temperature: float) -> ChatOpenAI:
    """Model qua API kiểu OpenAI (Ollama). Tạo một lần cho mỗi bộ tham số."""
    return ChatOpenAI(model=model, base_url=base_url, api_key="ollama", temperature=temperature)


def bo_think(text: str) -> str:
    """Bỏ phần <think>…</think> mà một số model (Qwen3) để lẫn trong câu trả lời."""
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()


def la_cau_tra_loi(m: AnyMessage) -> bool:
    """Tin AI có nội dung và không gọi tool."""
    return isinstance(m, AIMessage) and bool(m.content) and not m.tool_calls


def vi_tri_yeu_cau_cuoi(messages: list[AnyMessage]) -> int:
    """Vị trí tin nhắn cuối của người dùng (đầu yêu cầu hiện tại)."""
    return max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=0)


def hoi_thoai_hien_thi(messages: list[AnyMessage]) -> list[dict]:
    """Hội thoại dạng [{role, content}] cho giao diện.

    Bỏ các bước gọi tool; mỗi yêu cầu chỉ giữ câu trả lời cuối (bỏ bản nháp bị chấm trượt).
    """
    tin = []
    for m in messages:
        if isinstance(m, HumanMessage):
            tin.append({"role": "user", "content": m.content})
        elif la_cau_tra_loi(m):
            moi = {"role": "assistant", "content": bo_think(m.content)}
            if tin and tin[-1]["role"] == "assistant":
                tin[-1] = moi
            else:
                tin.append(moi)
    return tin
