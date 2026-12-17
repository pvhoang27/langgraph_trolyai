"""Dùng TroLy.AI từ code Python (app, notebook): một graph + một bộ nhớ SQLite cho mọi người dùng."""

import os
import sqlite3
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

    def xu_ly(self, user_id: str, thread_id: str, tin_nhan: str, tieu_chuan: str = "") -> KetQua:
        """Chạy một yêu cầu trong một cuộc trò chuyện."""
        s = self.graph.invoke(
            {"messages": [HumanMessage(tin_nhan)], "tieu_chuan": tieu_chuan},
            self.config(user_id, thread_id),
            context=self.context(user_id),
        )
        return KetQua(
            tra_loi=bo_think(s["messages"][-1].content),
            nhan_xet=s["nhan_xet"],
            da_dat=s["da_dat"],
            can_hoi_nguoi_dung=s["can_hoi_nguoi_dung"],
            so_lan_cham=s["so_lan_cham"],
        )

    def lich_su(self, user_id: str, thread_id: str) -> list[dict]:
        """Hội thoại của một cuộc trò chuyện, dạng [{role, content}] cho giao diện."""
        s = self.graph.get_state(self.config(user_id, thread_id))
        return hoi_thoai_hien_thi(s.values.get("messages", []))

    def workspace(self, user_id: str) -> Path:
        return self.context(user_id).workspace()
