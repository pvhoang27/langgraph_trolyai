"""State của graph và khuôn kết quả của Evaluator."""

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class TrangThai(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    tieu_chuan: str
    """Tiêu chuẩn thành công Evaluator dùng để chấm."""
    nhan_xet: str
    """Nhận xét gần nhất của Evaluator (không đưa vào messages)."""
    da_dat: bool
    can_hoi_nguoi_dung: bool
    so_lan_cham: int
    """Số lần đã chấm trong yêu cầu hiện tại (node bat_dau đặt lại về 0)."""


class DanhGia(BaseModel):
    nhan_xet: str = Field(description="Nhận xét cụ thể về câu trả lời của trợ lý")
    da_dat: bool = Field(description="True nếu câu trả lời đạt tất cả tiêu chuẩn")
    can_hoi_nguoi_dung: bool = Field(
        description="True nếu trợ lý đang hỏi người dùng hoặc không thể làm tiếp khi thiếu thông tin"
    )
