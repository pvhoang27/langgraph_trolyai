"""Giao diện Gradio cho TroLy.AI: python app.py

Mỗi trình duyệt có một mã người dùng ngẫu nhiên lưu trong localStorage (gr.BrowserState):
mở lại trang hay khởi động lại app vẫn là cùng người, cùng workspace, cùng hội thoại.
"""

import os
import re
import sys
import uuid
from pathlib import Path

import gradio as gr
from dotenv import load_dotenv

THU_MUC = Path(__file__).parent
sys.path.insert(0, str(THU_MUC / "src"))   # chạy được cả khi chưa `pip install -e .`
load_dotenv(THU_MUC / ".env")

from trolyai import TroLyAI  # noqa: E402

_HOP_LE = re.compile(r"^[0-9a-f]{32}$")
tro_ly = TroLyAI(os.getenv("TROLYAI_DATA", THU_MUC / "data"))


def phien_hop_le(phien: dict | None) -> dict:
    """BrowserState do trình duyệt gửi lên: không tin, kiểm tra rồi mới dùng."""
    phien = dict(phien or {})
    for khoa in ("nguoi_dung", "thread"):
        if not _HOP_LE.match(str(phien.get(khoa, ""))):
            phien[khoa] = uuid.uuid4().hex
    return phien


# ─── Callbacks ────────────────────────────────────────────────────────

def khi_mo_trang(phien):
    phien = phien_hop_le(phien)
    return phien, tro_ly.lich_su(phien["nguoi_dung"], phien["thread"]), ""


def hien_cau_hoi(phien, tin_nhan: str):
    """Bước 1: hiện ngay câu hỏi lên khung chat, xóa ô nhập."""
    phien = phien_hop_le(phien)
    lich_su = tro_ly.lich_su(phien["nguoi_dung"], phien["thread"])
    if tin_nhan.strip():
        lich_su.append({"role": "user", "content": tin_nhan})
    return phien, lich_su, "", tin_nhan


def tra_loi(phien, tin_nhan: str, tieu_chuan: str):
    """Bước 2: chạy agent rồi vẽ lại hội thoại từ checkpoint."""
    nguoi_dung, thread = phien["nguoi_dung"], phien["thread"]
    if not tin_nhan.strip():
        return tro_ly.lich_su(nguoi_dung, thread), gr.skip()
    try:
        kq = tro_ly.xu_ly(nguoi_dung, thread, tin_nhan, tieu_chuan)
    except Exception as e:
        lich_su = tro_ly.lich_su(nguoi_dung, thread)
        lich_su.append({"role": "assistant", "content": f"⚠️ Lỗi: {e}"})
        return lich_su, ""

    if kq.can_hoi_nguoi_dung:
        trang_thai = "❓ Trợ lý cần thêm thông tin"
    elif kq.da_dat:
        trang_thai = "✅ Đạt tiêu chuẩn"
    else:
        trang_thai = "⚠️ Chưa đạt sau số lần làm lại tối đa"
    danh_gia = f"**Kiểm duyệt:** {trang_thai} · {kq.so_lan_cham} lần chấm\n\n{kq.nhan_xet}"
    return tro_ly.lich_su(nguoi_dung, thread), danh_gia


def cuoc_tro_chuyen_moi(phien):
    """Giữ người dùng (và workspace), mở thread mới: hội thoại trống."""
    phien = phien_hop_le(phien)
    phien["thread"] = uuid.uuid4().hex
    return phien, [], ""


# ─── UI ───────────────────────────────────────────────────────────────

with gr.Blocks(title="TroLy.AI") as app:
    phien = gr.BrowserState({}, storage_key="trolyai_phien")
    cho_xu_ly = gr.State("")

    gr.Markdown("# TroLy.AI\nTrợ lý AI doanh nghiệp: tìm thông tin · tính toán · viết và lưu báo cáo")

    chatbot = gr.Chatbot(label="Hội thoại", height=480)
    danh_gia = gr.Markdown()

    tin_nhan = gr.Textbox(
        label="Yêu cầu",
        placeholder="Ví dụ: Nghiên cứu thị trường trà sữa tại TP.HCM và lưu báo cáo",
        lines=2,
    )
    tieu_chuan = gr.Textbox(
        label="Tiêu chuẩn thành công (tùy chọn, giữ nguyên giữa các lượt)",
        placeholder="Ví dụ: Có số liệu thị trường, 3 đối thủ chính và đề xuất cụ thể",
    )
    with gr.Row():
        nut_gui = gr.Button("Gửi", variant="primary", scale=3)
        nut_moi = gr.Button("Cuộc trò chuyện mới", scale=1)

    app.load(khi_mo_trang, [phien], [phien, chatbot, danh_gia])

    for su_kien in (nut_gui.click, tin_nhan.submit):
        su_kien(
            hien_cau_hoi, [phien, tin_nhan], [phien, chatbot, tin_nhan, cho_xu_ly]
        ).then(
            tra_loi, [phien, cho_xu_ly, tieu_chuan], [chatbot, danh_gia]
        )

    nut_moi.click(cuoc_tro_chuyen_moi, [phien], [phien, chatbot, danh_gia])


if __name__ == "__main__":
    app.launch(
        server_name=os.getenv("HOST", "0.0.0.0"),
        server_port=int(os.getenv("PORT", "7860")),
        share=os.getenv("GRADIO_SHARE") == "1",
        theme=gr.themes.Soft(primary_hue="blue", neutral_hue="slate"),
    )
