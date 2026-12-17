# TroLy.AI: trợ lý AI doanh nghiệp (cấu trúc chuẩn LangGraph)

Agent **Worker + Evaluator** trên LangGraph: Worker dùng tool để tìm web, tính toán, lưu/đọc báo cáo; Evaluator chấm câu trả lời theo tiêu chuẩn người dùng đặt, chưa đạt thì Worker làm lại. Bộ nhớ SQLite, giao diện Gradio, nhiều người dùng tách riêng. Model chạy qua Ollama (mặc định `qwen3:14b`), tìm web bằng DuckDuckGo: không cần API key.

## Graph

```
START → bat_dau → worker ──(gọi tool)──► tools ──► worker
                    │
                    └──(trả lời)──► evaluator ──(chưa đạt, còn lượt)──► worker
                                        └──(đạt / cần hỏi người dùng / hết lượt)──► END
```

| Node | Làm gì |
|---|---|
| `bat_dau` | Đầu mỗi yêu cầu: `so_lan_cham = 0`, xóa kết quả chấm cũ, điền tiêu chuẩn mặc định |
| `worker` | LLM có 5 tool; bị chấm trượt thì nhận thêm nhận xét để làm lại |
| `tools` | `ToolNode` chạy tool |
| `evaluator` | LLM không có tool, trả về `DanhGia` (Structured Output); được xem danh sách tool đã chạy để kiểm tra |

## Cấu trúc

```
trolyai/
├── langgraph.json          khai báo graph cho `langgraph dev` / LangGraph Server
├── pyproject.toml          thư viện + cài đặt gói (pip install -e .)
├── .env.example
├── src/trolyai/
│   ├── context.py          Context: user_id, model, base_url, thư mục dữ liệu, số lần chấm tối đa
│   ├── state.py            TrangThai (State) + DanhGia
│   ├── prompts.py          prompt Worker / Evaluator
│   ├── tools.py            5 tool, lấy workspace từ runtime.context
│   ├── nodes.py            bat_dau, worker, evaluator, sau_evaluator
│   ├── graph.py            dựng graph; xuất `graph` (không bộ nhớ) và `tao_graph(checkpointer)`
│   ├── api.py              TroLyAI: một graph + SQLite cho mọi người dùng; xu_ly(), lich_su()
│   └── utils.py            lay_llm, bo_think, hoi_thoai_hien_thi…
├── app.py                  giao diện Gradio
├── tests/                  chạy bằng model giả, không cần GPU
├── trolyai_kaggle.ipynb    chạy tất cả trên Kaggle
└── data/                   (tự tạo khi chạy) memory.db + workspaces/<user_id>/
```

## Một graph cho mọi người dùng

Không dựng graph riêng cho từng người. Ai đang hỏi được truyền qua **context** mỗi lần gọi:

```python
graph.invoke(
    {"messages": [HumanMessage("Tính ROI ...")], "tieu_chuan": ""},
    {"configurable": {"thread_id": "lan__cuoc_1"}},   # cuộc trò chuyện → bộ nhớ
    context=Context(user_id="lan"),                    # người dùng → workspace
)
```

Tool nhận context qua `ToolRuntime`, LLM không thấy tham số này:

```python
@tool
def ghi_bao_cao(ten_file: str, noi_dung: str, runtime: ToolRuntime[Context]) -> str:
    thu_muc = runtime.context.workspace()   # data/workspaces/lan/
```

`api.TroLyAI` gói lại cho gọn: `xu_ly(user_id, thread_id, tin_nhan, tieu_chuan)`, `lich_su(user_id, thread_id)`. `thread_id` thật được ghép thành `<user_id>__<thread_id>`, nên người này không mở được cuộc trò chuyện của người khác.

## Chạy trên máy

Cần Ollama đang chạy và đã `ollama pull qwen3:14b` (model 14B cần GPU khoảng 10 GB; máy yếu thì dùng Kaggle).

```bash
pip install -e .            # cài gói trolyai + thư viện
cp .env.example .env        # tùy chọn: đổi model, cổng...
python app.py               # http://localhost:7860
```

Chạy test (không cần Ollama):

```bash
pip install pytest
python -m pytest -q
```

Xem graph bằng LangGraph Studio (tùy chọn, cần đăng nhập LangSmith miễn phí):

```bash
pip install -e ".[dev]"
langgraph dev               # mở Studio, nhập user_id trong mục context
```

## Chạy trên Kaggle (model miễn phí)

Import `trolyai_kaggle.ipynb`, Settings: **GPU T4 x2**, Internet **On** → **Run All** trong phiên **Draft**. Notebook:

1. Ghi ra đúng các file của dự án (`%%writefile`), `pip install -e .`, chạy **test**.
2. Cài Ollama + `qwen3:14b`.
3. Dùng `TroLyAI` từ Python: nghiên cứu + lưu báo cáo, tính ROI, mở cuộc trò chuyện mới. Sau mỗi yêu cầu **xem lại lượt chạy** từ checkpoint: node nào chạy, gọi tool gì, `nhan_xet` / `so_lan_cham` đổi ra sao; graph tô màu kèm số lần đi qua.
4. Chạy `python app.py` ở nền, in link `https://….gradio.live`.
5. Nén `data/` + `output/` thành `output.zip`: giải nén ngay trong thư mục này.

## Khác bản từng bước (`../step_by_step/trolyai_basic/`)

| Bản từng bước | Bản này |
|---|---|
| Mọi thứ trong `agent_core.py`, mỗi người dùng một graph | Tách file theo chuẩn LangGraph; **một graph**, người dùng truyền qua `Context` |
| Tool viết lại 3 lần ở 3 file | Một chỗ: `tools.py` |
| `ghi_bao_cao` / `doc_tai_lieu` không chặn `../` | Mọi tool file kiểm tra đường dẫn nằm trong workspace; `user_id` chỉ nhận chữ, số, `_`, `-` |
| `tinh_toan` dùng `eval` | Tính bằng cây cú pháp (AST), chỉ nhận số, phép toán và vài hàm toán |
| Giới hạn 3 lần chấm tính trên cả thread | Node `bat_dau` đặt lại cho mỗi yêu cầu |
| Nhận xét `[Evaluator]` lưu vào `messages` | Nhận xét chỉ nằm trong state |
| Evaluator "tin là đã lưu file" | Evaluator xem danh sách tool đã chạy |
| Mã người dùng = `hash(IP)`: đổi mỗi lần chạy app, chung cho người cùng IP | Mã ngẫu nhiên lưu trong trình duyệt (`gr.BrowserState`) |
| Reset không xóa bộ nhớ | "Cuộc trò chuyện mới" mở thread mới; workspace vẫn giữ |
| Bản nháp bị chấm trượt hiện trong chat | Mỗi yêu cầu chỉ hiện câu trả lời cuối |
| Không có test, không có `langgraph.json` | `tests/` (23 test) + `langgraph.json` |
