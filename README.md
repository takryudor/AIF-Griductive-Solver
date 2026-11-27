# AIF-Griductive-Solver

> **Đồ án 2 — Môn Cơ sở Trí tuệ Nhân tạo (CSC14003)**  
> Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM (HCMUS)

Hệ thống giải tự động trò chơi suy luận logic dạng lưới **Griductive** không đoán mò (*No-guess Solver*), xây dựng trên **Logic Mệnh đề (Propositional Logic)**, **Mã hóa CNF** và **Bộ giải DPLL SAT Solver tự cài đặt** bằng Python (không sử dụng thư viện SAT solver bên ngoài như `pysat`, `z3`, `scipy`,...).

---

## 1. Danh sách Thành viên & Phân công

| Vai trò | MSSV | Họ và Tên | Phạm vi phụ trách chính | Tài liệu chi tiết |
| :------ | :--: | :-------- | :---------------------- | :---------------- |
| **TV1** | 24120470 | **Dương Phan Minh Trí** | Nhóm trưởng; Biểu diễn Logic, `VarManager`, `CNFEncoder` (Core + Extensions), `DirectSemanticEvaluator`, tích hợp & đóng gói | [tv1_mt_cnf.md](docs/tv1_mt_cnf.md) |
| **TV2** | 24120240 | **Võ Lân Tuấn** | Bộ giải `DPLLSolver` tự cài đặt (Unit Propagation, Conflict Detection, Backtracking, heuristic `default` & `dlis`, Metrics) | [tv2_lt_dpll.md](docs/tv2_lt_dpll.md) |
| **TV3** | 24120238 | **Phạm Anh Tuấn** | `Board`, `GameEngine` (tách biệt Secret/Public), `LogicAgent` (Entailment, Uniqueness, Trace, Hint) & `AgentBackend` | [tv3_at_agent.md](docs/tv3_at_agent.md) |
| **TV4** | 24120249 | **Võ Nguyễn Việt Hoàng** | Ứng dụng Desktop GUI (PySide6, song ngữ Anh–Việt, Highlight manh mối, Phán đoán thủ công, Hint, Auto-Solve) & Video Demo | [tv4_vh_gui.md](docs/tv4_vh_gui.md) |
| **TV5** | 24120290 | **Lê Tấn Dũng** | JSON Schema, Bộ dữ liệu Puzzle ($3\times3, 4\times4, 5\times5$, Extensions, Edge Cases), QA, Benchmark tự động & Báo cáo | [tv5_td_qa.md](docs/tv5_td_qa.md) |

---

## 2. Tính năng Chính & Ngôn ngữ Manh mối

- **Zero-Knowledge & No-Guess Rule:** `LogicAgent`, `CNFEncoder`, `AgentBackend` và các benchmark runner chỉ tiếp nhận tri thức công khai $KB_t$ (tuyệt đối không đọc `secret_role` hay manh mối của thẻ úp). Mọi phán đoán đều được kiểm chứng kéo theo logic ($KB_t \models C_i$ hoặc $KB_t \models \neg C_i$); phân biệt rõ `NOT_PROVABLE`, `CONTRADICTED`, `INCONSISTENT` và `SOLVED`.
- **6 Manh mối cốt lõi (Core Clues):** `FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST` trên 4 loại vùng (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`).
- **3 Manh mối mở rộng (Extensions):**
  - `PARITY`: Ràng buộc tính chẵn/lẻ số tội phạm trong một vùng.
  - `COMPARE_COUNT`: So sánh số lượng tội phạm giữa hai vùng (`>`, `<`, `=`, `>=`, `<=`).
  - `COMPOUND`: Manh mối phức hợp bằng mã hóa Tseitin với 6 toán tử (`NOT`, `AND`, `OR`, `XOR`, `IMPLIES`, `IFF`, độ sâu lồng tối đa 2).
- **Custom DPLL SAT Solver:** Hỗ trợ hai chiến lược chọn biến `default` (tất định theo thứ tự biến) và `dlis` (Dynamic Largest Individual Sum), ghi nhận đầy đủ `decisions`, `propagations`, `backtracks`, `runtime`.
- **Desktop GUI (PySide6):** Giao diện tương tác trực quan, hỗ trợ chuyển đổi trực tiếp **English / Tiếng Việt**, highlight vùng manh mối, gợi ý (`Hint`), giải tự động từng bước (`Auto Solve`), và nhật ký suy luận (`Trace Log`).

---

## 3. Cấu trúc Thư mục

```text
AIF-Griductive-Solver/
├── main.py                     # Entrypoint khởi chạy Desktop GUI (AgentBackend thật)
├── requirements.txt            # Danh sách thư viện (PySide6, pytest, matplotlib)
├── README.md                   # Hướng dẫn cài đặt và sử dụng
├── data/
│   └── puzzles/                # Bộ 35 câu đố JSON chuẩn hóa
│       ├── 3x3/                # Các câu đố lưới 3x3
│       ├── 4x4/                # Các câu đố lưới 4x4
│       ├── 5x5/                # Các câu đố lưới 5x5 (stress cases)
│       ├── extensions/         # Câu đố kiểm thử PARITY, COMPARE_COUNT, COMPOUND
│       └── edge_cases/         # Ca biên (mơ hồ / mâu thuẫn)
├── src/
│   ├── logic/                  # [TV1] VarManager, CNFEncoder, DirectSemanticEvaluator, coords
│   ├── solver/                 # [TV2] Custom DPLL SAT Solver (default & dlis)
│   ├── engine/                 # [TV3] Board, GameEngine (giữ trạng thái ẩn)
│   ├── agent/                  # [TV3] LogicAgent, AgentBackend, DeductionTraceLogger
│   ├── gui/                    # [TV4] Ứng dụng Desktop PySide6 (song ngữ EN/VI)
│   └── experiments/            # [TV5] Benchmark runners, difficulty scorer, generator, reporting
├── tests/                      # Bộ kiểm thử đơn vị & tích hợp (pytest)
└── docs/                       # Đặc tả đề bài, JSON schema và tài liệu từng thành viên
```

---

## 4. Hướng dẫn Cài đặt & Chạy Chương trình

### 4.1. Cài đặt môi trường (Python 3.10+)

```bash
# Tạo và kích hoạt môi trường ảo
python3 -m venv .venv
source .venv/bin/activate      # Linux / macOS
# .venv\Scripts\activate       # Windows

# Cài đặt thư viện cần thiết
pip install -r requirements.txt
```

### 4.2. Khởi chạy ứng dụng Desktop GUI

```bash
# Mở ứng dụng GUI ở màn hình chính
python main.py

# Hoặc mở trực tiếp một tệp câu đố cụ thể
python main.py --real-puzzle data/puzzles/3x3/puzzle_3x3_01.json
```

*(Tương đương với `python -m src.gui.app`.)*

### 4.3. Chạy bộ kiểm thử (Unit & Integration Tests)

```bash
# Chạy toàn bộ test suite (bao gồm cả GUI tests ở chế độ headless)
QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg pytest -v
```

### 4.4. Chạy thực nghiệm Benchmark (Default vs. DLIS)

```bash
# Benchmark LogicAgent dùng DPLL mặc định
python -m src.experiments.benchmark --runner logic-agent --output reports/benchmark/logic-agent

# Benchmark LogicAgent dùng heuristic DLIS
python -m src.experiments.benchmark --runner logic-agent-dlis --output reports/benchmark/logic-agent-dlis
```

Kết quả CSV, bảng Markdown và biểu đồ so sánh được xuất tại `reports/benchmark/`. Xem chi tiết quy ước metrics tại [src/experiments/README.md](src/experiments/README.md).

---

## 5. Quy tắc Học thuật Bắt buộc

1. **Không dùng SAT solver bên ngoài** (`pysat`, `z3`, `ortools`, `scipy`,...). Toàn bộ thuật toán DPLL và CNF Encoder do nhóm tự cài đặt.
2. **Bảo toàn ranh giới Zero-Knowledge:** `LogicAgent` và tầng GUI chỉ truy cập trạng thái công khai do `GameEngine` cung cấp, không bao giờ đọc `secret_role` hoặc manh mối của thẻ còn úp.
3. **Minh bạch Generative AI:** Toàn bộ việc sử dụng công cụ AI hỗ trợ được kê khai đầy đủ tại Phụ lục A của báo cáo nộp kèm.
