"""Dùng TroLy.AI từ code Python (app, notebook): một graph + một bộ nhớ SQLite cho mọi người dùng."""

import os
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from trolyai.context import Context
from trolyai.graph import tao_graph
from trolyai.utils import bo_think, hoi_thoai_hien_thi


@dataclass
class KetQua:
    tra_loi: str
    nhan_xet: str
    da_dat: bool
    can_hoi_nguoi_dung: bool
    so_lan_cham: int


def _ket_qua(s: dict) -> KetQua:
    return KetQua(
        tra_loi=bo_think(s["messages"][-1].content),
        nhan_xet=s["nhan_xet"],
        da_dat=s["da_dat"],
        can_hoi_nguoi_dung=s["can_hoi_nguoi_dung"],
        so_lan_cham=s["so_lan_cham"],
    )


def _rut_gon(text: str, toi_da: int = 80) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= toi_da else text[: toi_da - 1] + "…"


_NHAN_TOOL = {
    "tim_kiem_web": lambda a: f"🔎 Tìm web: {_rut_gon(a.get('truy_van', ''))}",
    "tinh_toan_kinh_doanh": lambda a: f"🧮 Tính: `{_rut_gon(a.get('bieu_thuc', ''))}`",
    "ghi_bao_cao": lambda a: f"💾 Lưu file {a.get('ten_file', '')}",
    "doc_tai_lieu": lambda a: f"📖 Đọc {a.get('ten_file', '')}",
    "xem_workspace": lambda a: "📂 Xem workspace",
}


def _mo_ta_buoc(ten_node: str, thay_doi: dict) -> Iterator[str]:
    """Một update của graph.stream → các dòng tiến trình cho người dùng."""
    if ten_node == "worker":
        tin = thay_doi["messages"][-1]
        if tin.tool_calls:
            for tc in tin.tool_calls:
                nhan = _NHAN_TOOL.get(tc["name"])
                yield nhan(tc["args"]) if nhan else f"🔧 {tc['name']}"
        else:
            yield "✍️ Đã viết câu trả lời, đang chấm…"
    elif ten_node == "evaluator":
        if thay_doi["da_dat"]:
            yield "✅ Đạt"
        elif thay_doi["can_hoi_nguoi_dung"]:
            yield "❓ Cần hỏi thêm người dùng"
        else:
            yield f"🔁 Chưa đạt (lần {thay_doi['so_lan_cham']}): {_rut_gon(thay_doi['nhan_xet'], 120)}"


class TroLyAI:
    def __init__(self, thu_muc_du_lieu: str | Path | None = None):
        self.thu_muc_du_lieu = Path(thu_muc_du_lieu or os.getenv("TROLYAI_DATA", "data"))
        self.thu_muc_du_lieu.mkdir(parents=True, exist_ok=True)
        ket_noi = sqlite3.connect(self.thu_muc_du_lieu / "memory.db", check_same_thread=False)
        self.graph = tao_graph(SqliteSaver(ket_noi))

    def context(self, user_id: str) -> Context:
        return Context(user_id=user_id, thu_muc_du_lieu=str(self.thu_muc_du_lieu))

    @staticmethod
    def config(user_id: str, thread_id: str) -> dict:
        """thread_id gắn kèm user_id: người này không mở được cuộc trò chuyện của người khác."""
        return {"configurable": {"thread_id": f"{user_id}__{thread_id}"}, "recursion_limit": 60}

    def xu_ly_tung_buoc(
        self, user_id: str, thread_id: str, tin_nhan: str, tieu_chuan: str = ""
    ) -> Iterator[str | KetQua]:
        """Chạy một yêu cầu, báo từng bước (str) ngay khi xong; phần tử cuối là KetQua."""
        config = self.config(user_id, thread_id)
        for cap_nhat in self.graph.stream(
            {"messages": [HumanMessage(tin_nhan)], "tieu_chuan": tieu_chuan},
            config,
            context=self.context(user_id),
            stream_mode="updates",
        ):
            for ten_node, thay_doi in cap_nhat.items():
                yield from _mo_ta_buoc(ten_node, thay_doi or {})
        yield _ket_qua(self.graph.get_state(config).values)

    def xu_ly(self, user_id: str, thread_id: str, tin_nhan: str, tieu_chuan: str = "") -> KetQua:
        """Chạy một yêu cầu trong một cuộc trò chuyện."""
        *_, kq = self.xu_ly_tung_buoc(user_id, thread_id, tin_nhan, tieu_chuan)
        return kq

    def lich_su(self, user_id: str, thread_id: str) -> list[dict]:
        """Hội thoại của một cuộc trò chuyện, dạng [{role, content}] cho giao diện."""
        s = self.graph.get_state(self.config(user_id, thread_id))
        return hoi_thoai_hien_thi(s.values.get("messages", []))

    def workspace(self, user_id: str) -> Path:
        return self.context(user_id).workspace()
