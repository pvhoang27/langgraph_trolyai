"""TroLy.AI: Worker (có tool) + Evaluator (chấm theo tiêu chuẩn) + bộ nhớ SQLite.

    START → worker ──(gọi tool)──► tools ──► worker
              │
              └──(trả lời)──► evaluator ──(chưa đạt, còn lượt)──► worker
                                  └──(đạt / cần hỏi người dùng / hết lượt)──► END
"""

import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from pydantic import BaseModel, Field

from tools import tao_tools

MODEL_NAME = os.getenv("MODEL_NAME", "qwen3:14b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
SO_LAN_CHAM_TOI_DA = int(os.getenv("SO_LAN_CHAM_TOI_DA", "3"))
TIEU_CHUAN_MAC_DINH = "Câu trả lời rõ ràng, chính xác, đầy đủ và hữu ích cho doanh nghiệp."

PROMPT_WORKER = """Bạn là TroLy.AI, trợ lý AI cho doanh nghiệp Việt Nam.
Thời gian hiện tại: {thoi_gian}

Bạn có thể tìm thông tin trên web, tính toán số liệu kinh doanh, viết báo cáo và lưu/đọc file trong workspace của người dùng.

Tiêu chuẩn câu trả lời phải đạt:
{tieu_chuan}

Nguyên tắc:
- Trả lời bằng tiếng Việt tự nhiên, chuyên nghiệp.
- Cần số liệu mới: dùng tim_kiem_web. Cần tính: dùng tinh_toan_kinh_doanh, không tự nhẩm.
- Viết báo cáo: lưu bằng ghi_bao_cao và nói rõ tên file.
- Thiếu thông tin chỉ người dùng mới biết: hỏi rõ, bắt đầu bằng "Câu hỏi:".
- Làm xong thì trả lời trực tiếp, không hỏi thêm."""

PROMPT_LAM_LAI = """

Câu trả lời trước của bạn bị người kiểm duyệt đánh giá CHƯA ĐẠT:
{nhan_xet}
Hãy làm lại và khắc phục tất cả các điểm trên."""

PROMPT_EVALUATOR = """Bạn là người kiểm duyệt câu trả lời của một trợ lý AI.

Tiêu chuẩn thành công:
{tieu_chuan}

Nguyên tắc:
- Chỉ đặt da_dat=True khi câu trả lời đạt TẤT CẢ tiêu chuẩn.
- Nhận xét phải cụ thể, làm theo được.
- Trợ lý nói đã lưu file thì coi như đã lưu.
- Trợ lý đang hỏi người dùng thông tin cần thiết thì đặt can_hoi_nguoi_dung=True."""


class TrangThai(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    tieu_chuan: str
    nhan_xet: str
    da_dat: bool
    can_hoi_nguoi_dung: bool
    so_lan_cham: int


class DanhGia(BaseModel):
    nhan_xet: str = Field(description="Nhận xét cụ thể về câu trả lời của trợ lý")
    da_dat: bool = Field(description="True nếu câu trả lời đạt tất cả tiêu chuẩn")
    can_hoi_nguoi_dung: bool = Field(
        description="True nếu trợ lý đang hỏi người dùng hoặc không thể làm tiếp khi thiếu thông tin"
    )


@dataclass
class KetQua:
    tra_loi: str
    nhan_xet: str
    da_dat: bool
    can_hoi_nguoi_dung: bool
    so_lan_cham: int


def mo_bo_nho(duong_dan: Path) -> SqliteSaver:
    """Một checkpointer SQLite dùng chung cho mọi người dùng (phân biệt bằng thread_id)."""
    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(duong_dan, check_same_thread=False))


def _llm(temperature: float) -> ChatOpenAI:
    return ChatOpenAI(model=MODEL_NAME, base_url=OLLAMA_BASE_URL, api_key="ollama", temperature=temperature)


def _bo_think(text: str) -> str:
    """Bỏ phần <think>…</think> mà một số model (Qwen3) để lẫn trong câu trả lời."""
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()


def _la_cau_tra_loi(m: AnyMessage) -> bool:
    return isinstance(m, AIMessage) and bool(m.content) and not m.tool_calls


class TroLyAI:
    """Trợ lý của một người dùng: bộ tool trỏ vào workspace của họ.

    Một người dùng có thể có nhiều cuộc trò chuyện, mỗi cuộc là một thread_id.
    """

    def __init__(self, workspace: Path, bo_nho: SqliteSaver):
        tools = tao_tools(workspace)
        self._worker_llm = _llm(0.3).bind_tools(tools)
        self._evaluator_llm = _llm(0.1).with_structured_output(DanhGia)

        g = StateGraph(TrangThai)
        g.add_node("worker", self._worker)
        g.add_node("tools", ToolNode(tools))
        g.add_node("evaluator", self._evaluator)
        g.add_edge(START, "worker")
        g.add_conditional_edges("worker", tools_condition, {"tools": "tools", END: "evaluator"})
        g.add_edge("tools", "worker")
        g.add_conditional_edges("evaluator", self._sau_evaluator, ["worker", END])
        self.graph = g.compile(checkpointer=bo_nho)

    # ─── Nodes ────────────────────────────────────────────────────────

    def _worker(self, s: TrangThai) -> dict:
        he_thong = PROMPT_WORKER.format(
            thoi_gian=datetime.now().strftime("%d/%m/%Y %H:%M"),
            tieu_chuan=s["tieu_chuan"],
        )
        if s["so_lan_cham"] > 0 and not s["da_dat"]:
            he_thong += PROMPT_LAM_LAI.format(nhan_xet=s["nhan_xet"])
        return {"messages": [self._worker_llm.invoke([SystemMessage(he_thong), *s["messages"]])]}

    def _evaluator(self, s: TrangThai) -> dict:
        cau_tra_loi = _bo_think(s["messages"][-1].content)
        lich_su = [
            f"{'Người dùng' if isinstance(m, HumanMessage) else 'Trợ lý'}: {_bo_think(m.content)[:500]}"
            for m in s["messages"][:-1]
            if isinstance(m, HumanMessage) or _la_cau_tra_loi(m)
        ][-6:]
        try:
            dg: DanhGia = self._evaluator_llm.invoke([
                SystemMessage(PROMPT_EVALUATOR.format(tieu_chuan=s["tieu_chuan"])),
                HumanMessage(
                    "Hội thoại trước đó:\n" + ("\n".join(lich_su) or "(không có)")
                    + f"\n\nCâu trả lời cần chấm:\n{cau_tra_loi}"
                ),
            ])
        except Exception as e:
            # Không chấm được thì vẫn trả câu trả lời cho người dùng, không làm lại.
            dg = DanhGia(nhan_xet=f"Không chấm được ({e}).", da_dat=True, can_hoi_nguoi_dung=False)
        return {
            "nhan_xet": dg.nhan_xet,
            "da_dat": dg.da_dat,
            "can_hoi_nguoi_dung": dg.can_hoi_nguoi_dung,
            "so_lan_cham": s["so_lan_cham"] + 1,
        }

    @staticmethod
    def _sau_evaluator(s: TrangThai) -> str:
        if s["da_dat"] or s["can_hoi_nguoi_dung"] or s["so_lan_cham"] >= SO_LAN_CHAM_TOI_DA:
            return END
        return "worker"

    # ─── API ──────────────────────────────────────────────────────────

    def xu_ly(self, thread_id: str, tin_nhan: str, tieu_chuan: str = "") -> KetQua:
        """Chạy một yêu cầu. Lượt chấm được đếm lại từ 0 cho mỗi yêu cầu."""
        s = self.graph.invoke(
            {
                "messages": [HumanMessage(tin_nhan)],
                "tieu_chuan": tieu_chuan.strip() or TIEU_CHUAN_MAC_DINH,
                "nhan_xet": "",
                "da_dat": False,
                "can_hoi_nguoi_dung": False,
                "so_lan_cham": 0,
            },
            {"configurable": {"thread_id": thread_id}, "recursion_limit": 60},
        )
        return KetQua(
            tra_loi=_bo_think(s["messages"][-1].content),
            nhan_xet=s["nhan_xet"],
            da_dat=s["da_dat"],
            can_hoi_nguoi_dung=s["can_hoi_nguoi_dung"],
            so_lan_cham=s["so_lan_cham"],
        )

    def lich_su(self, thread_id: str) -> list[dict]:
        """Hội thoại của một thread dạng [{role, content}].

        Bỏ các bước gọi tool; mỗi lượt chỉ giữ câu trả lời cuối (bỏ bản nháp bị chấm trượt).
        """
        s = self.graph.get_state({"configurable": {"thread_id": thread_id}})
        tin = []
        for m in s.values.get("messages", []):
            if isinstance(m, HumanMessage):
                tin.append({"role": "user", "content": m.content})
            elif _la_cau_tra_loi(m):
                moi = {"role": "assistant", "content": _bo_think(m.content)}
                if tin and tin[-1]["role"] == "assistant":
                    tin[-1] = moi
                else:
                    tin.append(moi)
        return tin
