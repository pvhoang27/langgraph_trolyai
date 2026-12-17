"""Các node và hàm định tuyến của graph."""

from datetime import datetime

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END
from langgraph.runtime import Runtime, get_runtime

from trolyai import utils
from trolyai.context import Context
from trolyai.prompts import PROMPT_EVALUATOR, PROMPT_LAM_LAI, PROMPT_WORKER, TIEU_CHUAN_MAC_DINH
from trolyai.state import DanhGia, TrangThai
from trolyai.tools import TOOLS


def _ctx(runtime: Runtime[Context]) -> Context:
    return runtime.context or Context()


def bat_dau(state: TrangThai) -> dict:
    """Đầu mỗi yêu cầu: đếm lại lượt chấm từ 0, xóa kết quả chấm của yêu cầu trước."""
    return {
        "tieu_chuan": (state.get("tieu_chuan") or "").strip() or TIEU_CHUAN_MAC_DINH,
        "nhan_xet": "",
        "da_dat": False,
        "can_hoi_nguoi_dung": False,
        "so_lan_cham": 0,
    }


def worker(state: TrangThai, runtime: Runtime[Context]) -> dict:
    """LLM có tool: trả lời, hoặc gọi tool. Bị chấm trượt thì nhận thêm nhận xét để làm lại."""
    ctx = _ctx(runtime)
    he_thong = PROMPT_WORKER.format(
        thoi_gian=datetime.now().strftime("%d/%m/%Y %H:%M"),
        tieu_chuan=state["tieu_chuan"],
    )
    if state["so_lan_cham"] > 0 and not state["da_dat"]:
        he_thong += PROMPT_LAM_LAI.format(nhan_xet=state["nhan_xet"])

    llm = utils.lay_llm(ctx.model, ctx.base_url, 0.3).bind_tools(TOOLS)
    return {"messages": [llm.invoke([SystemMessage(he_thong), *state["messages"]])]}


def evaluator(state: TrangThai, runtime: Runtime[Context]) -> dict:
    """LLM thứ hai, không có tool: chấm câu trả lời cuối theo tiêu chuẩn."""
    ctx = _ctx(runtime)
    tin = state["messages"]
    dau = utils.vi_tri_yeu_cau_cuoi(tin)

    truoc_do = [
        f"{'Người dùng' if isinstance(m, HumanMessage) else 'Trợ lý'}: {utils.bo_think(m.content)[:500]}"
        for m in tin[:dau]
        if isinstance(m, HumanMessage) or utils.la_cau_tra_loi(m)
    ][-6:]
    cong_cu = [f"- {m.name}: {str(m.content)[:300]}" for m in tin[dau:] if isinstance(m, ToolMessage)]

    noi_dung = (
        "Hội thoại trước đó:\n" + ("\n".join(truoc_do) or "(không có)")
        + f"\n\nYêu cầu hiện tại của người dùng:\n{tin[dau].content}"
        + "\n\nCông cụ đã chạy cho yêu cầu này:\n" + ("\n".join(cong_cu) or "(không có)")
        + f"\n\nCâu trả lời cần chấm:\n{utils.bo_think(tin[-1].content)}"
    )
    try:
        llm = utils.lay_llm(ctx.model, ctx.base_url, 0.1).with_structured_output(DanhGia)
        dg: DanhGia = llm.invoke([
            SystemMessage(PROMPT_EVALUATOR.format(tieu_chuan=state["tieu_chuan"])),
            HumanMessage(noi_dung),
        ])
    except Exception as e:
        # Không chấm được thì vẫn trả câu trả lời cho người dùng, không làm lại.
        dg = DanhGia(nhan_xet=f"Không chấm được ({e}).", da_dat=True, can_hoi_nguoi_dung=False)

    return {
        "nhan_xet": dg.nhan_xet,
        "da_dat": dg.da_dat,
        "can_hoi_nguoi_dung": dg.can_hoi_nguoi_dung,
        "so_lan_cham": state["so_lan_cham"] + 1,
    }


def sau_evaluator(state: TrangThai) -> str:
    """Đạt / cần hỏi người dùng / hết lượt chấm → kết thúc; còn lại → worker làm lại."""
    toi_da = _ctx(get_runtime(Context)).so_lan_cham_toi_da
    if state["da_dat"] or state["can_hoi_nguoi_dung"] or state["so_lan_cham"] >= toi_da:
        return END
    return "worker"
