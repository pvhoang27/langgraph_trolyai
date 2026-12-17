# TroLy.AI: Trợ lý AI doanh nghiệp với LangGraph

Trợ lý AI cho doanh nghiệp Việt Nam: nghiên cứu thị trường trên web, tính toán số liệu kinh doanh, viết và lưu báo cáo, nhớ ngữ cảnh qua nhiều lượt, **tự chấm câu trả lời trước khi gửi**, phục vụ nhiều người dùng với dữ liệu tách riêng.

Dự án là các file Python (không phải notebook), chạy như một ứng dụng thật: `python app.py`. Notebook `langgraph_trolyai_kaggle.ipynb` chạy toàn bộ trên Kaggle bằng model miễn phí, không cần API key.

## Kiến trúc

```
START → worker ──(gọi tool?)──► tools ──┐
          ▲         └── không ──► evaluator ──► END  (đạt / cần hỏi người dùng / đã 3 lần chấm)
          │                          │
          └──────── chưa đạt ────────┘
```

| Thành phần | Vai trò |
|---|---|
| `worker` | LLM có tool: tìm web, lưu/đọc báo cáo, tính toán, xem workspace |
| `tools` | `ToolNode` chạy tool, trả kết quả về worker |
| `evaluator` | LLM thứ hai chấm theo **tiêu chuẩn thành công** người dùng nhập; trả về Structured Output (`da_dat_tieu_chuan`, `can_them_thong_tin`, `phan_hoi`) |
| `SqliteSaver` | Lưu hội thoại vào `memory.db` theo `thread_id = trolyai_<mã người dùng>` |

## Các file

| File | Nội dung |
|---|---|
| `tools_module.py` | Bộ 6 tool dùng chung: `tim_kiem_web`, `doc_file`, `ghi_file`, `liet_ke_files`, `chay_python`, `tinh_toan`. File chỉ đọc/ghi trong `sandbox_workspace/` (chặn `../`); `chay_python` chạy trong tiến trình con, timeout 15 giây |
| `test_tools.py` | Chạy thử từng tool, không cần LLM |
| `session_manager.py` | `PhienLamViec` (mỗi người dùng một phiên, `thread_id`, thư mục `workspaces/<user>/`) và `QuanLyPhien` (tạo/đóng phiên) |
| `agent_session_aware.py` | `tao_tools_cho_phien(thu_muc)`: tạo bộ tool riêng trỏ vào thư mục của từng người |
| `test_multi_user.py` | Mô phỏng 2 người dùng chạy song song (asyncio), kiểm tra phiên và thư mục tách riêng |
| `agent_core.py` | Lớp `TroLyAI`: dựng graph Worker + Evaluator + SQLite, hàm `xu_ly_yeu_cau(tin_nhan, tieu_chuan)` |
| `app.py` | Giao diện Gradio: mở trang là tạo phiên + trợ lý riêng; có ô tiêu chuẩn thành công và nút Reset |
| `langgraph_trolyai_kaggle.ipynb` | Chạy tất cả trên Kaggle |

Thứ tự đọc: tools → session → agent_core → app.

## Chạy trên Kaggle

1. **File → Import Notebook**, chọn `langgraph_trolyai_kaggle.ipynb`.
2. **Settings:** Accelerator = **GPU T4 x2**, Internet = **On**.
3. **Run All** trong phiên **Draft**: cần giữ phiên mở để dùng giao diện.

Notebook ghi ra đúng các file `.py` này (`%%writefile`) rồi chạy:

| Phần | Làm gì |
|---|---|
| 1. Tools | `!python test_tools.py` |
| 2. Session | `!python test_multi_user.py`, rồi 2 người cùng ghi `ghi_chu.md` mà không đè nhau |
| 3. TroLy.AI | Tạo trợ lý, chạy 3 yêu cầu (nghiên cứu + lưu báo cáo, tính ROI, hỏi lại việc đã làm). Sau mỗi yêu cầu **xem lại lượt chạy** từ checkpoint: node nào chạy, gọi tool gì, Evaluator chấm gì; graph tô màu kèm số lần đi qua (`worker ×4`) |
| 4. Giao diện | Chạy `python app.py` ở nền, in link `https://….gradio.live` |
| Tải output | Gom vào `output/` và nén `output.zip` |

Khoảng 10–15 phút tới giao diện (phần lớn là tải model ~9 GB). Mỗi yêu cầu có tìm web có thể mất vài phút vì Worker và Evaluator đều là model 14B.

## Output

Giải nén `output.zip` ngay trong thư mục này:

```
output/
├── workspaces/<user>/…        file trợ lý tạo cho từng người (vd: ca_phe_hanoi.md)
├── sandbox_workspace/…        file từ test_tools.py
├── memory.db                  bộ nhớ hội thoại (mở bằng DB Browser for SQLite)
├── graph.png                  sơ đồ graph
├── luong_*.png                graph tô màu cho từng yêu cầu
├── luong_chi_tiet.md          từng bước của từng yêu cầu
└── app.log                    log của giao diện
```

Chat trên giao diện xong muốn lấy cả file mới thì chạy lại cell tải output.

## Thay đổi so với bản gốc

Mọi chỗ sửa có ghi `(Sửa)` trong code.

| File | Thay đổi | Lý do |
|---|---|---|
| `agent_core.py` | 2 dòng `ChatOpenAI("gpt-4o-mini")` → model qua Ollama, đọc từ biến môi trường `MODEL_NAME` (mặc định `qwen3:14b`) và `OLLAMA_BASE_URL` | Chạy miễn phí. Qwen3 gọi tool ổn định |
| `tools_module.py`, `agent_session_aware.py`, `agent_core.py` | `GoogleSerperAPIWrapper` → `DuckDuckGoSearchAPIWrapper(region="vn-vi")`, giữ tên biến `serper` | Serper cần API key, DuckDuckGo miễn phí |
| `app.py` | Thêm `share=os.getenv("GRADIO_SHARE") == "1"` | Trên Kaggle cần link công khai để mở giao diện |

Bản gốc dùng LangSmith để theo dõi (cần API key); ở đây thay bằng cell xem lại lượt chạy trong notebook.

## Điều đáng chú ý trong code (giữ nguyên, không sửa)

- **Giới hạn 3 vòng chấm tính trên cả thread**, không phải từng yêu cầu: `_dinh_tuyen_evaluator` đếm mọi tin `[Evaluator]` trong lịch sử. Từ yêu cầu thứ 2–3 trở đi, Evaluator chấm trượt cũng kết thúc luôn, không cho Worker làm lại. Xem `luong_chi_tiet.md`: yêu cầu đầu có thể `worker → … → evaluator → worker`, các yêu cầu sau chỉ còn một lần chấm.
- **Mã người dùng đổi mỗi lần khởi động app**: `app.py` lấy `hash(IP) % 10000`, mà `hash()` của Python đổi theo từng tiến trình. Tắt rồi chạy lại app thì cùng một người sẽ thành mã khác, mất bộ nhớ cũ. Ngược lại, Reset không xóa bộ nhớ vì `thread_id` chỉ phụ thuộc mã người dùng.
- Mọi người vào qua link `gradio.live` có thể bị coi là **cùng một IP**, nên cùng một mã người dùng và dùng chung bộ nhớ.
- Tool trong `agent_core.py` (`ghi_bao_cao`, `doc_tai_lieu`) **không kiểm tra `../`** như `tools_module.py`; tên file do LLM đặt có thể ghi ra ngoài workspace.
- Tin `[Evaluator] …` được lưu vào `messages`, nên lượt sau Worker đọc thấy nhận xét cũ như tin của chính trợ lý.
- `chay_python` gọi lệnh `python`: trên máy chỉ có `python3` (nhiều bản Ubuntu) thì tool báo lỗi. Kaggle có sẵn `python`.
