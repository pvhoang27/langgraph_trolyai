"""Model giả để chạy test không cần Ollama/GPU.

Worker và Evaluator đọc kịch bản từ `KichBan`: test nào cần hành vi gì thì đặt trước.
"""

import uuid

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda

from trolyai import utils
from trolyai.state import DanhGia


class KichBan:
    def __init__(self):
        self.goi_tool: list[tuple[str, dict]] = []   # worker gọi lần lượt các tool này, rồi trả lời
        self.ket_qua_cham: list[bool] = []          # lần chấm thứ i: đạt hay không (hết danh sách → đạt)
        self.so_lan_worker = 0
        self.so_lan_cham = 0
        self.prompt_worker: list[str] = []


class ModelGia(BaseChatModel):
    kich_ban: KichBan

    @property
    def _llm_type(self) -> str:
        return "gia"

    def bind_tools(self, tools, **kw):
        return self

    def with_structured_output(self, schema, **kw):
        def cham(messages):
            kb = self.kich_ban
            dat = kb.ket_qua_cham[kb.so_lan_cham] if kb.so_lan_cham < len(kb.ket_qua_cham) else True
            kb.so_lan_cham += 1
            return DanhGia(nhan_xet="Tốt." if dat else "Thiếu số liệu.", da_dat=dat, can_hoi_nguoi_dung=False)

        return RunnableLambda(cham)

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        kb = self.kich_ban
        kb.so_lan_worker += 1
        kb.prompt_worker.append(messages[0].content)
        da_goi = sum(1 for m in messages if isinstance(m, ToolMessage))
        if da_goi < len(kb.goi_tool):
            ten, args = kb.goi_tool[da_goi]
            tin = AIMessage(content="", tool_calls=[{"name": ten, "args": args, "id": uuid.uuid4().hex[:8]}])
        else:
            tin = AIMessage(content=f"<think>...</think>Trả lời lần {kb.so_lan_worker}")
        return ChatResult(generations=[ChatGeneration(message=tin)])


@pytest.fixture
def kich_ban(monkeypatch, tmp_path):
    """Thay model thật bằng model giả; dữ liệu ghi vào thư mục tạm."""
    kb = KichBan()
    monkeypatch.setattr(utils, "lay_llm", lambda *a, **k: ModelGia(kich_ban=kb))
    monkeypatch.setenv("TROLYAI_DATA", str(tmp_path))
    return kb
