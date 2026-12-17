# TroLy.AI: bản gọn

Agent Worker + Evaluator + bộ nhớ SQLite, giao diện Gradio. Model chạy qua Ollama (mặc định `qwen3:14b`).

```
trolyai/
├── tools.py    tao_tools(thu_muc): 5 tool, chỉ làm việc trong workspace của một người dùng
├── agent.py    TroLyAI: graph worker → tools → evaluator, xu_ly(thread_id, ...), lich_su(thread_id)
├── app.py      Giao diện Gradio
└── data/       (tự tạo khi chạy) memory.db + workspaces/<người dùng>/
```

## Chạy

```bash
ollama pull qwen3:14b          # Ollama phải đang chạy
pip install -r requirements.txt
cd trolyai && python app.py    # http://localhost:7860
```

Biến môi trường (tùy chọn): `MODEL_NAME`, `OLLAMA_BASE_URL`, `SO_LAN_CHAM_TOI_DA` (mặc định 3),
`TROLYAI_DATA` (thư mục dữ liệu), `PORT`, `GRADIO_SHARE=1` (link công khai, dùng trên Kaggle).

## Khác bản cũ

| Bản cũ | Bản này |
|---|---|
| Tool viết 3 lần (tools_module, agent_session_aware, agent_core) | Một chỗ: `tools.py` |
| `ghi_bao_cao`/`doc_tai_lieu` không chặn `../` | Mọi tool file kiểm tra đường dẫn nằm trong workspace |
| `tinh_toan` dùng `eval` | Tính bằng cây cú pháp (AST), chỉ nhận số, phép toán và vài hàm toán |
| Giới hạn 3 lần chấm tính trên cả thread | Đếm lại từ 0 cho mỗi yêu cầu (`so_lan_cham` trong state) |
| Nhận xét `[Evaluator]` lưu vào `messages` | Nhận xét chỉ nằm trong state, hiện ở ô "Kiểm duyệt" riêng |
| Mã người dùng = `hash(IP)`: đổi mỗi lần chạy app, chung cho người cùng IP | Mã ngẫu nhiên lưu trong trình duyệt (`gr.BrowserState`) |
| Reset không xóa bộ nhớ | "Cuộc trò chuyện mới" mở thread mới; workspace vẫn giữ |
| Mỗi trợ lý mở một kết nối SQLite | Một checkpointer dùng chung; mở lại trang thì hội thoại cũ hiện lại |
| Bản nháp bị chấm trượt hiện trong chat | Mỗi lượt chỉ hiện câu trả lời cuối |

## Chạy trên Kaggle (model miễn phí)

Import `trolyai_kaggle.ipynb`, Settings: **GPU T4 x2**, Internet **On** → **Run All** trong phiên **Draft**. Notebook:

1. Ghi ra đúng `requirements.txt`, `tools.py`, `agent.py`, `app.py` (`%%writefile`), cài thư viện, chạy Ollama + `qwen3:14b`.
2. Dùng `TroLyAI` từ Python: nghiên cứu + lưu báo cáo, tính ROI, rồi mở **cuộc trò chuyện mới** (hội thoại trống nhưng workspace vẫn còn file). Sau mỗi yêu cầu **xem lại lượt chạy** từ checkpoint: node nào chạy, gọi tool gì, `nhan_xet` / `so_lan_cham` đổi ra sao; graph tô màu kèm số lần đi qua.
3. Chạy `python app.py` ở nền với `GRADIO_SHARE=1`, in link `https://….gradio.live`.
4. Nén `data/` (memory.db + workspaces) và `output/` (ảnh luồng chạy, log) thành `output.zip`: giải nén ngay trong thư mục này.
