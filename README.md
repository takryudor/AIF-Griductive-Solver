# AIF-Griductive-Solver

> **Đồ án 2 — Môn Cơ sở Trí tuệ Nhân tạo (CSC14003)**  
> Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM (HCMUS)

Hệ thống giải tự động trò chơi suy luận logic dạng lưới **Griductive** không đoán mò (_No-guess Solver_), dựa trên **Logic Mệnh đề (Propositional Logic)**, **Mã hóa CNF** và **Bộ giải DPLL SAT Solver tự cài đặt** bằng Python (không sử dụng các thư viện SAT solver bên ngoài như `pysat`, `z3`, `scipy`,...).

---

## 1. Danh sách Thành viên & Phân công

| Vai trò | MSSV     | Họ và Tên                | Nhánh Git                | Phạm vi phụ trách chính                                                                                      | Tài liệu chi tiết                       |
| :------ | :------- | :----------------------- | :----------------------- | :----------------------------------------------------------------------------------------------------------- | :-------------------------------------- |
| **TV1** | 24120470 | **Dương Phan Minh Trí**  | `feature/logic-cnf`      | Biểu diễn Logic, Variable Manager, CNF Encoder (Core + Extensions), Direct Semantic Evaluator                | [tv1_mt_cnf.md](docs/tv1_mt_cnf.md)     |
| **TV2** | 24120240 | **Võ Lân Tuấn**          | `feature/dpll-solver`    | DPLL SAT Solver tự cài đặt (Unit propagation, Conflict detection, Backtracking, Metrics) & Hỗ trợ Extensions | [tv2_lt_dpll.md](docs/tv2_lt_dpll.md)   |
| **TV3** | 24120238 | **Phạm Anh Tuấn**        | `feature/agent-engine`   | Board, Game Engine (Secret/Public separation) & Deductive Logic Agent (Entailment, Uniqueness, Trace, Hint)  | [tv3_at_agent.md](docs/tv3_at_agent.md) |
| **TV4** | 24120249 | **Võ Nguyễn Việt Hoàng** | `feature/gui-app`        | Giao diện đồ họa (GUI), Highlight manh mối, Phán đoán thủ công, Auto-Solve & Video Demo                      | [tv4_vh_gui.md](docs/tv4_vh_gui.md)     |
| **TV5** | 24120290 | **Lê Tấn Dũng**          | `feature/qa-experiments` | JSON Schema, Bộ dữ liệu Puzzle ($3\times3, 4\times4, 5\times5$), QA, Benchmark tự động & Tổng hợp Báo cáo    | [tv5_td_qa.md](docs/tv5_td_qa.md)       |

---

## 2. Lộ trình thực hiện (3 Phases — Chốt tiến độ Thứ Bảy hàng tuần)

- **Phase 1 (08/11/2026 – Thứ Bảy, 14/11/2026):** Thiết kế cấu trúc dữ liệu (JSON schema), thống nhất interface giữa các module và cài đặt độc lập các thành phần cốt lõi (DPLL Solver, CNF Encoder 6 core clues, Board & Game Engine, Khung GUI cơ bản, Bộ puzzle $3\times3, 4\times4$).
- **Phase 2 (15/11/2026 – Thứ Bảy, 21/11/2026 — CODE FREEZE):** Tích hợp Deductive Logic Agent, nối hoàn chỉnh Engine–Agent–GUI (Hint, Auto-Solve, Highlight), cài đặt 2 manh mối mở rộng (Extensions), và hoàn thiện 100% mã nguồn trước hạn nộp 1 tuần.
- **Phase 3 (22/11/2026 – Thứ Bảy, 28/11/2026):** Chạy thực nghiệm benchmark ($3\times3, 4\times4, 5\times5$), vẽ biểu đồ, hoàn thiện Báo cáo PDF (LaTeX), quay Video Demo 5–10 phút và đóng gói nộp bài.

---

## 3. Cấu trúc Thư mục (Phase 1)

Định dạng JSON dùng chung, gồm 6 loại manh mối cốt lõi và 2 extensions Phase 2 (`PARITY`, `COMPARE_COUNT`), được đặc tả tại [docs/context/puzzle_schema.md](docs/context/puzzle_schema.md).

```text
AIF-Griductive-Solver/
├── docs/                       # Tài liệu phân công & định hướng chi tiết từng thành viên
│   ├── tv1_mt_cnf.md
│   ├── tv2_lt_dpll.md
│   ├── tv3_at_agent.md
│   ├── tv4_vh_gui.md
│   └── tv5_td_qa.md
├── data/
│   └── puzzles/                # Bộ câu đố chuẩn hóa JSON
│       ├── 3x3/
│       └── 4x4/
├── src/
│   ├── __init__.py
│   ├── solver/                 # [TV2] DPLL SAT Solver tự cài đặt
│   │   ├── __init__.py
│   │   └── dpll.py
│   ├── logic/                  # [TV1] Quản lý biến, CNF Encoder & Semantic Evaluator
│   │   ├── __init__.py
│   │   ├── var_manager.py
│   │   ├── cnf_encoder.py
│   │   └── semantic_evaluator.py
│   ├── engine/                 # [TV3] Mô hình bàn cờ & Game Engine
│   │   ├── __init__.py
│   │   ├── board.py
│   │   └── game_engine.py
│   └── gui/                    # [TV4] Giao diện đồ họa người dùng
│       ├── __init__.py
│       └── app.py
├── tests/                      # Unit tests độc lập cho Phase 1
│   ├── __init__.py
│   ├── test_dpll.py            # [TV2]
│   ├── test_encoder.py         # [TV1]
│   ├── test_engine.py          # [TV3]
│   └── test_puzzle_schema.py   # [TV5]
├── requirements.txt
└── README.md
```

> **Lưu ý:** Các module của Phase 2 (`src/agent/`, `src/experiments/`, `data/puzzles/5x5/`, `main.py`) sẽ được bổ sung sau khi hoàn tất Phase 1 để giữ cấu trúc gọn gàng, tránh gây nhiễu trong giai đoạn phát triển lõi.

---

## 4. Hướng dẫn Cài đặt & Quy trình làm việc Git

### Cài đặt môi trường (Python 3.10+)

```bash
# Tạo và kích hoạt môi trường ảo
python3 -m venv .venv
source .venv/bin/activate      # Linux / macOS
# .venv\Scripts\activate       # Windows

# Cài đặt thư viện cần thiết
pip install -r requirements.txt
```

### Chạy kiểm thử (Unit Tests)

```bash
pytest -v
```

### Chạy benchmark (Phase 2)

```bash
python -m src.experiments.benchmark --repeats 3 --timeout 5
```

Xuất CSV, Markdown và biểu đồ tại `reports/benchmark/`. Runner mặc định đo các module core hiện có; extensions được ghi `UNSUPPORTED` trong khi chờ tích hợp LogicAgent/encoder. Xem [hướng dẫn và quy ước metrics](src/experiments/README.md).

### Quy trình Git cho thành viên

1. **Pull code mới nhất từ `develop` (hoặc `main`):**
   ```bash
   git checkout main
   git pull origin main
   ```
2. **Chuyển sang nhánh của mình để làm việc** (ví dụ TV2):
   ```bash
   git checkout -b feature/dpll-solver
   ```
3. **Đọc kỹ file mô tả task trong `docs/tvX_...md`** trước khi code.
4. **Commit nhỏ, rõ ràng và chỉ sửa các file thuộc phạm vi phụ trách** (hoặc báo nhóm trước nếu cần chỉnh interface chung).
5. **Chạy `pytest` pass 100%** trước khi tạo Pull Request (PR) vào `develop` vào Thứ Bảy hàng tuần.

---

## 5. Quy tắc Học thuật Bắt buộc

1. **Tuyệt đối không dùng thư viện SAT bên ngoài** (`pysat`, `z3`, `ortools`, `scipy`,...). Thuật toán DPLL và CNF Encoder phải do nhóm tự cài đặt hoàn toàn.
2. **Tách biệt tri thức ẩn và công khai:** `LogicAgent` (Phase 2) tuyệt đối không được đọc `secret_role` hay manh mối của thẻ còn úp trong `GameEngine`.
3. **Kê khai Generative AI:** Nếu sử dụng công cụ AI để tham khảo hoặc gợi ý boilerplate, ghi chú lại prompt và cách tự kiểm chứng để tổng hợp vào Phụ lục báo cáo.
