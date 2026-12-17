# TroLy.AI từng bước

Xây trợ lý AI doanh nghiệp qua 3 bước, mỗi bước một thư mục chạy độc lập. Code giữ nguyên như khóa học, chỉ đổi sang model và công cụ tìm kiếm miễn phí. Bản viết lại cho chắc chắn hơn nằm ở [`../trolyai/`](../trolyai/).

| Bước | Thư mục | File | Học được gì |
|---|---|---|---|
| 1 | `tools_module/` | `tools_module.py`, `test_tools.py` | Đóng gói tool thành module: docstring là mô tả cho LLM, sandbox file (chặn `../`), chạy Python trong tiến trình con có timeout |
| 2 | `session_isolation/` | `session_manager.py`, `agent_session_aware.py`, `test_multi_user.py` (+ bản sao `tools_module.py`) | Mỗi người dùng một phiên, `thread_id` và thư mục làm việc riêng; tạo bộ tool trỏ vào thư mục của từng người |
| 3 | `trolyai_basic/` | `agent_core.py`, `app.py` (+ bản sao `session_manager.py`) | Ghép lại: Worker (có tool) + Evaluator (Structured Output) + `SqliteSaver`, giao diện Gradio |

Bản sao trong bước 2 và 3 giúp mỗi thư mục tự chạy được, không phải import chéo.

## Chạy trên Kaggle

Import `step_by_step_kaggle.ipynb`, Settings: **GPU T4 x2**, Internet **On** → **Run All** trong phiên **Draft**.

| Phần | Làm gì |
|---|---|
| Bước 1 | `cd tools_module && python test_tools.py` |
| Bước 2 | `cd session_isolation && python test_multi_user.py`, rồi 2 người cùng ghi `ghi_chu.md` mà không đè nhau |
| Bước 3 | Tạo trợ lý, chạy 3 yêu cầu (nghiên cứu + lưu báo cáo, tính ROI, hỏi lại việc đã làm). Sau mỗi yêu cầu **xem lại lượt chạy** từ checkpoint: node nào chạy, gọi tool gì, Evaluator chấm gì; graph tô màu kèm số lần đi qua (`worker ×4`) |
| Giao diện | `cd trolyai_basic && python app.py` ở nền, in link `https://….gradio.live` |
| Tải output | `output.zip`: giải nén ngay trong thư mục này |

Notebook ghi ra đúng các file `.py` của từng thư mục (`%%writefile`), giữ nguyên cấu trúc. File zip chỉ chứa dữ liệu sinh ra (`sandbox_workspace/`, `workspaces/`, `memory.db`, ảnh luồng chạy, log), giữ đường dẫn nên giải nén là vào đúng thư mục từng bước.

## Thay đổi so với code gốc

Mọi chỗ sửa có ghi `(Sửa)` trong code.

| File | Thay đổi | Lý do |
|---|---|---|
| `agent_core.py` | 2 dòng `ChatOpenAI("gpt-4o-mini")` → model qua Ollama, đọc từ biến môi trường `MODEL_NAME` (mặc định `qwen3:14b`) và `OLLAMA_BASE_URL` | Chạy miễn phí. Qwen3 gọi tool ổn định |
| `tools_module.py`, `agent_session_aware.py`, `agent_core.py` | `GoogleSerperAPIWrapper` → `DuckDuckGoSearchAPIWrapper(region="vn-vi")`, giữ tên biến `serper` | Serper cần API key |
| `app.py` | Thêm `share=os.getenv("GRADIO_SHARE") == "1"` | Trên Kaggle cần link công khai |

Bản gốc theo dõi bằng LangSmith (cần API key); ở đây thay bằng cell xem lại lượt chạy.

## Lỗi của code gốc (giữ nguyên để học, đã sửa trong `../trolyai/`)

- **Giới hạn 3 lần chấm tính trên cả thread**, không phải từng yêu cầu: `_dinh_tuyen_evaluator` đếm mọi tin `[Evaluator]` trong lịch sử. Từ yêu cầu thứ 2 trở đi, chấm trượt cũng kết thúc luôn. Notebook cho thấy rõ: yêu cầu 1 có nhiều vòng `evaluator`, yêu cầu 2 chỉ còn một.
- **Mã người dùng đổi mỗi lần khởi động app**: `hash(IP)` của Python đổi theo từng tiến trình, nên tắt rồi chạy lại app là mất bộ nhớ cũ. Mọi người vào qua link `gradio.live` có thể chung một IP, tức chung một người dùng.
- **Reset không xóa bộ nhớ**: `thread_id` chỉ phụ thuộc mã người dùng.
- **Tool file trong `agent_core.py` không chặn `../`** như `tools_module.py`.
- **Tin `[Evaluator]` lưu vào `messages`**: lượt sau Worker đọc nhận xét cũ như tin của chính trợ lý; giao diện hiện cả bản nháp bị chấm trượt.
- Bộ tool được viết lại 3 lần ở 3 file, mỗi bản một kiểu.
- `chay_python` gọi lệnh `python`: máy chỉ có `python3` thì tool báo lỗi (Kaggle có sẵn `python`).
