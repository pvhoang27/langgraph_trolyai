"""Tool: tính toán an toàn và cô lập workspace. Không cần LLM."""

from types import SimpleNamespace

import pytest

from trolyai.context import Context
from trolyai.tools import doc_tai_lieu, ghi_bao_cao, tinh_bieu_thuc, tinh_toan_kinh_doanh, xem_workspace


def rt(user_id, tmp_path):
    """ToolRuntime giả: tool chỉ dùng runtime.context."""
    return SimpleNamespace(context=Context(user_id=user_id, thu_muc_du_lieu=str(tmp_path)))


def test_tinh_toan():
    assert tinh_bieu_thuc("(500000000 - 320000000) / 500000000 * 100") == 36
    assert tinh_bieu_thuc("2^10") == 1024
    assert "= 44" in tinh_toan_kinh_doanh.invoke({"bieu_thuc": "(180000000*0.4 - 50000000) / 50000000 * 100"})


@pytest.mark.parametrize("bieu_thuc", ["__import__('os').system('ls')", "().__class__", "9**999999", "open('x')"])
def test_tinh_toan_chan_code(bieu_thuc):
    assert tinh_toan_kinh_doanh.invoke({"bieu_thuc": bieu_thuc}).startswith("Lỗi tính toán")


def test_ghi_doc_trong_workspace(tmp_path):
    lan = rt("lan", tmp_path)
    assert "Đã lưu" in ghi_bao_cao.func(ten_file="bao_cao.md", noi_dung="# Q1", runtime=lan)
    assert doc_tai_lieu.func(ten_file="bao_cao.md", runtime=lan) == "# Q1"
    assert "bao_cao.md" in xem_workspace.func(runtime=lan)
    assert (tmp_path / "workspaces" / "lan" / "bao_cao.md").is_file()


@pytest.mark.parametrize("ten_file", ["../hack.md", "../../hack.md", "/tmp/hack.md", "."])
def test_chan_duong_dan_ra_ngoai(tmp_path, ten_file):
    assert ghi_bao_cao.func(ten_file=ten_file, noi_dung="x", runtime=rt("lan", tmp_path)).startswith("Lỗi")
    assert not (tmp_path / "workspaces" / "hack.md").exists()


def test_nguoi_nay_khong_doc_duoc_file_nguoi_kia(tmp_path):
    ghi_bao_cao.func(ten_file="bi_mat.md", noi_dung="của Lan", runtime=rt("lan", tmp_path))
    assert "Không có file" in doc_tai_lieu.func(ten_file="bi_mat.md", runtime=rt("minh", tmp_path))
    assert xem_workspace.func(runtime=rt("minh", tmp_path)) == "Workspace đang trống."


@pytest.mark.parametrize("user_id", ["../lan", "a/b", "", "x" * 65])
def test_user_id_khong_hop_le(user_id):
    with pytest.raises(ValueError):
        Context(user_id=user_id)


def test_llm_khong_thay_tham_so_runtime():
    assert set(ghi_bao_cao.tool_call_schema.model_json_schema()["properties"]) == {"ten_file", "noi_dung"}
