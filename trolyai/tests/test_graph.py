"""Graph với model giả: luồng Worker ⇄ tools → Evaluator, bộ nhớ, tách người dùng."""

from trolyai import KetQua, TroLyAI


def test_xu_ly_tung_buoc_bao_tien_trinh(kich_ban, tmp_path):
    kich_ban.goi_tool = [("ghi_bao_cao", {"ten_file": "bc.md", "noi_dung": "# Báo cáo"})]
    kich_ban.ket_qua_cham = [False, True]
    *cac_buoc, kq = TroLyAI(tmp_path).xu_ly_tung_buoc("lan", "t1", "Viết và lưu báo cáo")

    assert cac_buoc == [
        "💾 Lưu file bc.md",
        "✍️ Đã viết câu trả lời, đang chấm…",
        "🔁 Chưa đạt (lần 1): Thiếu số liệu.",
        "✍️ Đã viết câu trả lời, đang chấm…",
        "✅ Đạt",
    ]
    assert isinstance(kq, KetQua) and kq.da_dat and kq.so_lan_cham == 2


def test_goi_tool_roi_dat_ngay(kich_ban, tmp_path):
    kich_ban.goi_tool = [("ghi_bao_cao", {"ten_file": "bc.md", "noi_dung": "# Báo cáo"})]
    kq = TroLyAI(tmp_path).xu_ly("lan", "t1", "Viết và lưu báo cáo")

    assert kq.da_dat and kq.so_lan_cham == 1
    assert kq.tra_loi == "Trả lời lần 2"                    # đã bỏ <think>
    assert (tmp_path / "workspaces" / "lan" / "bc.md").read_text() == "# Báo cáo"


def test_cham_truot_thi_lam_lai_kem_nhan_xet(kich_ban, tmp_path):
    kich_ban.ket_qua_cham = [False, True]
    kq = TroLyAI(tmp_path).xu_ly("lan", "t1", "Phân tích thị trường")

    assert kq.da_dat and kq.so_lan_cham == 2
    assert "CHƯA ĐẠT" in kich_ban.prompt_worker[-1] and "Thiếu số liệu." in kich_ban.prompt_worker[-1]


def test_luot_cham_dem_lai_cho_moi_yeu_cau(kich_ban, tmp_path):
    kich_ban.ket_qua_cham = [False] * 100                    # luôn trượt
    tro_ly = TroLyAI(tmp_path)
    for cau in ["Yêu cầu 1", "Yêu cầu 2", "Yêu cầu 3"]:
        kq = tro_ly.xu_ly("lan", "t1", cau)
        assert not kq.da_dat and kq.so_lan_cham == 3        # yêu cầu nào cũng được chấm đủ 3 lần


def test_lich_su_chi_hien_cau_tra_loi_cuoi(kich_ban, tmp_path):
    kich_ban.ket_qua_cham = [False, True]
    tro_ly = TroLyAI(tmp_path)
    tro_ly.xu_ly("lan", "t1", "Câu 1")
    tro_ly.xu_ly("lan", "t1", "Câu 2")

    ls = tro_ly.lich_su("lan", "t1")
    assert [m["role"] for m in ls] == ["user", "assistant", "user", "assistant"]
    assert ls[1]["content"] == "Trả lời lần 2"               # bản nháp lần 1 bị trượt đã ẩn


def test_cuoc_tro_chuyen_va_nguoi_dung_tach_rieng(kich_ban, tmp_path):
    tro_ly = TroLyAI(tmp_path)
    tro_ly.xu_ly("lan", "t1", "Câu của Lan")

    assert tro_ly.lich_su("lan", "t2") == []                 # cuộc trò chuyện mới: trống
    assert tro_ly.lich_su("minh", "t1") == []                # cùng thread_id nhưng người khác: không thấy


def test_bo_nho_con_sau_khi_khoi_dong_lai(kich_ban, tmp_path):
    TroLyAI(tmp_path).xu_ly("lan", "t1", "Câu 1")
    assert len(TroLyAI(tmp_path).lich_su("lan", "t1")) == 2  # đọc lại từ memory.db


def test_graph_xuat_cho_langgraph_json():
    from trolyai.graph import graph

    assert set(graph.get_graph().nodes) >= {"bat_dau", "worker", "tools", "evaluator"}
