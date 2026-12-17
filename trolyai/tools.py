"""Bộ tool của TroLy.AI.

Mỗi người dùng có một bộ tool riêng, tạo bằng `tao_tools(thu_muc)`.
Các tool file chỉ đọc/ghi bên trong `thu_muc` đó.
"""

import ast
import math
import operator
from pathlib import Path

from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
from langchain_core.tools import BaseTool, tool

GIOI_HAN_KY_TU_DOC = 8000
SO_MU_TOI_DA = 100

_tim_kiem = DuckDuckGoSearchAPIWrapper(region="vn-vi")


# ─── Tính toán an toàn (không dùng eval) ──────────────────────────────

_PHEP_TINH = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_PHEP_MOT_NGOI = {ast.USub: operator.neg, ast.UAdd: operator.pos}
_HAM = {
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}


def _tinh(nut: ast.AST) -> float:
    if isinstance(nut, ast.Expression):
        return _tinh(nut.body)
    if isinstance(nut, ast.Constant) and type(nut.value) in (int, float):
        return nut.value
    if isinstance(nut, ast.BinOp) and type(nut.op) in _PHEP_TINH:
        trai, phai = _tinh(nut.left), _tinh(nut.right)
        if isinstance(nut.op, ast.Pow) and abs(phai) > SO_MU_TOI_DA:
            raise ValueError(f"số mũ quá lớn (tối đa {SO_MU_TOI_DA})")
        return _PHEP_TINH[type(nut.op)](trai, phai)
    if isinstance(nut, ast.UnaryOp) and type(nut.op) in _PHEP_MOT_NGOI:
        return _PHEP_MOT_NGOI[type(nut.op)](_tinh(nut.operand))
    if (
        isinstance(nut, ast.Call)
        and isinstance(nut.func, ast.Name)
        and nut.func.id in _HAM
        and not nut.keywords
    ):
        return _HAM[nut.func.id](*(_tinh(a) for a in nut.args))
    raise ValueError(f"không hỗ trợ: {ast.unparse(nut)}")


def tinh_bieu_thuc(bieu_thuc: str) -> float:
    return _tinh(ast.parse(bieu_thuc.replace("^", "**"), mode="eval"))


# ─── Bộ tool cho một người dùng ──────────────────────────────────────

def tao_tools(thu_muc: Path) -> list[BaseTool]:
    """Tạo bộ tool chỉ làm việc trong `thu_muc`."""
    thu_muc = Path(thu_muc).resolve()
    thu_muc.mkdir(parents=True, exist_ok=True)

    def duong_dan(ten_file: str) -> Path:
        p = (thu_muc / ten_file).resolve()
        if p == thu_muc or not p.is_relative_to(thu_muc):
            raise ValueError("chỉ dùng tên file, không dùng đường dẫn ra ngoài workspace")
        return p

    def danh_sach_file() -> list[Path]:
        return sorted(f for f in thu_muc.rglob("*") if f.is_file())

    @tool
    def tim_kiem_web(truy_van: str) -> str:
        """Tìm thông tin trên internet: thị trường, tin tức, đối thủ, số liệu thống kê."""
        try:
            return f"Kết quả cho '{truy_van}':\n{_tim_kiem.run(truy_van)}"
        except Exception as e:
            return f"Lỗi tìm kiếm: {e}"

    @tool
    def ghi_bao_cao(ten_file: str, noi_dung: str) -> str:
        """Lưu báo cáo/kết quả vào file trong workspace (ghi đè nếu đã có).

        ten_file: tên file đuôi .md hoặc .txt, ví dụ 'thi_truong_ca_phe.md'.
        noi_dung: toàn bộ nội dung cần lưu.
        """
        try:
            p = duong_dan(ten_file)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(noi_dung, encoding="utf-8")
            return f"Đã lưu '{ten_file}' ({p.stat().st_size:,} bytes)."
        except Exception as e:
            return f"Lỗi ghi file: {e}"

    @tool
    def doc_tai_lieu(ten_file: str) -> str:
        """Đọc một file đã lưu trong workspace. ten_file: tên file."""
        try:
            p = duong_dan(ten_file)
            if not p.is_file():
                co_san = [str(f.relative_to(thu_muc)) for f in danh_sach_file()]
                return f"Không có file '{ten_file}'. Các file hiện có: {co_san or 'chưa có'}"
            noi_dung = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return f"'{ten_file}' không phải file văn bản."
        except Exception as e:
            return f"Lỗi đọc file: {e}"
        if len(noi_dung) > GIOI_HAN_KY_TU_DOC:
            return noi_dung[:GIOI_HAN_KY_TU_DOC] + f"\n\n[... đã cắt, file dài {len(noi_dung):,} ký tự]"
        return noi_dung

    @tool
    def xem_workspace() -> str:
        """Liệt kê các file trong workspace."""
        files = danh_sach_file()
        if not files:
            return "Workspace đang trống."
        return "\n".join(f"{f.relative_to(thu_muc)} ({f.stat().st_size:,} bytes)" for f in files)

    @tool
    def tinh_toan_kinh_doanh(bieu_thuc: str) -> str:
        """Tính một biểu thức số: doanh thu, lợi nhuận, ROI, tỷ lệ %.

        Viết số liền, không dấu phân cách hàng nghìn. Hỗ trợ + - * / // % ** ^
        và sqrt, log, log10, exp, abs, round, min, max.
        Ví dụ: '(800000000 - 550000000) / 800000000 * 100'
        """
        try:
            ket_qua = tinh_bieu_thuc(bieu_thuc)
        except Exception as e:
            return f"Lỗi tính toán: {e}"
        if isinstance(ket_qua, float):
            return f"{bieu_thuc} = {ket_qua:,.4f}".rstrip("0").rstrip(".")
        return f"{bieu_thuc} = {ket_qua:,}"

    return [tim_kiem_web, ghi_bao_cao, doc_tai_lieu, xem_workspace, tinh_toan_kinh_doanh]
