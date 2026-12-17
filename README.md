# TroLy.AI: Trợ lý AI doanh nghiệp với LangGraph

Trợ lý AI cho doanh nghiệp Việt Nam: tìm thông tin trên web, tính toán số liệu kinh doanh, viết và lưu báo cáo, nhớ hội thoại, **tự chấm câu trả lời trước khi gửi** (Worker + Evaluator), phục vụ nhiều người dùng với dữ liệu tách riêng.

Repo có hai phần:

| Thư mục | Dành cho | Nội dung |
|---|---|---|
| [`step_by_step/`](step_by_step/) | **Học**: đi từng bước như khóa học | 3 thư mục: bộ công cụ → tách người dùng → trợ lý hoàn chỉnh. Giữ nguyên code gốc, chỉ đổi sang model và công cụ tìm kiếm miễn phí |
| [`trolyai/`](trolyai/) | **Dùng**: bản chuẩn của con trợ lý | Cấu trúc chuẩn LangGraph (`src/trolyai/`, `langgraph.json`, `tests/`), một graph cho mọi người dùng; sửa các lỗi của bản từng bước |

Nên đọc `step_by_step/` trước để hiểu từng mảnh ghép, rồi xem `trolyai/` để thấy cùng ý tưởng được viết lại cho chắc chắn hơn.

```
langgraph_trolyai/
├── step_by_step/
│   ├── tools_module/          bộ công cụ có sandbox
│   ├── session_isolation/     mỗi người dùng một phiên, một thư mục
│   ├── trolyai_basic/         Worker + Evaluator + SQLite + giao diện
│   ├── step_by_step_kaggle.ipynb
│   └── README.md
└── trolyai/
    ├── src/trolyai/           context, state, prompts, tools, nodes, graph, api
    ├── app.py, langgraph.json, pyproject.toml
    ├── tests/
    ├── trolyai_kaggle.ipynb
    └── README.md
```

## Kiến trúc chung

```
START → worker ──(gọi tool?)──► tools ──┐
          ▲         └── không ──► evaluator ──► END  (đạt / cần hỏi người dùng / hết lượt chấm)
          │                          │
          └──────── chưa đạt ────────┘
```

- **Worker**: LLM có tool (tìm web, lưu/đọc file, tính toán), tự quyết gọi tool nào, gọi mấy lần.
- **Evaluator**: LLM thứ hai, không có tool, chấm câu trả lời theo *tiêu chuẩn thành công* người dùng nhập; trả về Structured Output. Chưa đạt thì Worker làm lại kèm nhận xét.
- **Bộ nhớ**: checkpointer SQLite lưu hội thoại theo `thread_id`.

Cả hai vai dùng chung một model, chỉ khác prompt, nhiệt độ và cách trả kết quả.

## Chạy

Mỗi thư mục có một notebook Kaggle riêng, chạy bằng model miễn phí (**Qwen3 14B qua Ollama**), tìm web bằng **DuckDuckGo**, không cần API key:

1. **File → Import Notebook**, chọn `step_by_step/step_by_step_kaggle.ipynb` hoặc `trolyai/trolyai_kaggle.ipynb`.
2. **Settings:** Accelerator = **GPU T4 x2**, Internet = **On**.
3. **Run All** trong phiên **Draft** (giữ phiên mở để dùng giao diện). Khoảng 10–15 phút tới link giao diện `https://….gradio.live`.
4. Cell cuối tạo `output.zip`: giải nén **trong đúng thư mục của notebook đó**.
