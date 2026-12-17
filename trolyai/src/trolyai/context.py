"""Cấu hình cho mỗi lần chạy graph.

Truyền khi gọi: `graph.invoke(input, config, context=Context(user_id="lan"))`.
Node đọc qua `runtime.context`, tool đọc qua `runtime.context` (ToolRuntime).
Nhờ vậy một graph phục vụ được mọi người dùng: ai đang hỏi nằm trong context, không nằm trong graph.
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

_MA_HOP_LE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def _env(ten: str, mac_dinh: str):
    return field(default_factory=lambda: os.getenv(ten, mac_dinh))


@dataclass(kw_only=True)
class Context:
    user_id: str = "demo"
    """Mã người dùng: quyết định workspace. Chỉ gồm chữ, số, '_' và '-'."""

    model: str = _env("MODEL_NAME", "qwen3:14b")
    base_url: str = _env("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    thu_muc_du_lieu: str = _env("TROLYAI_DATA", "data")
    so_lan_cham_toi_da: int = field(default_factory=lambda: int(os.getenv("SO_LAN_CHAM_TOI_DA", "3")))

    def __post_init__(self):
        if not _MA_HOP_LE.fullmatch(self.user_id):
            raise ValueError(f"user_id không hợp lệ: {self.user_id!r}")

    def workspace(self) -> Path:
        """Thư mục làm việc riêng của người dùng (tự tạo nếu chưa có)."""
        thu_muc = (Path(self.thu_muc_du_lieu) / "workspaces" / self.user_id).resolve()
        thu_muc.mkdir(parents=True, exist_ok=True)
        return thu_muc
