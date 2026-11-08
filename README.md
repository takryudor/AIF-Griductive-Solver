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


<!-- BEGIN GRIDUCTIVE GUI -->
## GUI

Phase 1 now includes a complete PySide6 desktop GUI, a light lux3k theme,
56 sliced character portraits, and deterministic mock puzzles from 2×2 to 7×7.
No engine, agent, SAT/DPLL or CNF implementation is used by the GUI.

### Setup and run

```bash
python -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m src.gui.app
# Alternative:
python main.py
```

Runtime dependency added: `PySide6>=6.6,<7`; developer dependencies: `pytest`,
`pytest-qt`. Pre-existing dependencies and documentation were preserved.

The implementation is split into `src/gui/core/`, `mock/`, `services/`, `theme/`,
`pages/`, `widgets/`, `assets/` and `tools/`; tests are in `tests/gui/`.
The entry point creates the application; MainWindow handles navigation;
GameController alone talks to the backend through six public operations on a
serialized worker. See [GUI implementation and complete handoff](src/gui/README.md).

### Controls and media

Click a card, or use arrows then Enter/Space, to open its popup. C/I choose the
verdict. Ctrl+O loads; Ctrl+R restarts; Ctrl+H hints; Space steps/pauses; Esc closes
a popup, resumes pause, clears highlighting, or opens pause in that order.
Ctrl+M opens pause, F1 opens help, F11 toggles presentation mode,
Ctrl+Shift+R reloads faces. Buttons support keyboard activation.

Ctrl+Shift+S saves the game page as a timestamped 2× PNG in `screenshots/`.
Trace Export supports `.txt`/`.json`; rotating logs are in `logs/gui.log`.
Both runtime output folders are ignored by Git.

The supplied image was separated into 56 transparent 256×256 portraits, in
7-row × 8-column reading order. See the verified
[contact sheet](src/gui/assets/faces/_contact_sheet.png) and
[face workflow/mapping](src/gui/assets/faces/README.md). Edit a manifest file
mapping or replace a PNG, then choose View → Reload Faces. Rebuild with:

```bash
python -m src.gui.tools.slice_faces --input src/gui/assets/faces/source/faces_sheet.jpg --mode auto --remove-bg --size 256 --expected 56
```

### Puzzle JSON and backend handoff

JSON uses `name`, integer `size` 2–7, exactly N² `characters` with unique `coord`,
`name`, `profession`, optional `face`, structured `clues` and `initially_revealed`.
Clues carry `id`, `owner`, `type`, `text`, `region`, `params`; count parameters must
be in 0..region size. Unknown clue types and extra fields are accepted. Regions
can be rows, columns, eight-neighbors or explicit lists. See the full schema and
six-method TV3 contract in [src/gui/README.md](src/gui/README.md), plus the shipped
[3×3](src/gui/mock/puzzles/mock_3x3.json),
[4×4](src/gui/mock/puzzles/mock_4x4.json),
[5×5](src/gui/mock/puzzles/mock_5x5.json) examples.

```bash
python -m src.gui.tools.make_mock_puzzles --seed 42
QT_QPA_PLATFORM=offscreen pytest tests/gui -q
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.smoke_gui
```

The smoke tool exports every page and representative 2×2, 3×3, 5×5, 7×7 games,
popups and pause surfaces at default/minimum sizes. The GUI is mock-only;
scripted outcomes are not logical proofs and generated puzzles are not guaranteed
unique. Two-by-two fixtures may have multiple public clues owned by one card.

### Optional packaging

Install PyInstaller separately (not added to either requirements file), then run:

```bash
python -m PyInstaller --noconfirm --windowed --name GriductiveSolver --add-data "src/gui/assets:src/gui/assets" --add-data "src/gui/mock/puzzles:src/gui/mock/puzzles" main.py
```

Use `;` instead of `:` for older Windows PyInstaller versions. Asset lookup uses
one source/frozen resource helper. Packaging is documented, not built or verified.

### Recent Updates & Enhancements
- **Verdict Logic Fix**: Replaced mock scripted verdict order with a genuine public knowledge base entailment engine ($KB_t$), ensuring that all logically entailed cards are accepted without premature `NOT_PROVABLE` errors, while strictly rejecting unforced guesses.
- **Progressive Solvability Guarantee**: Puzzle generator now rigorously tests every puzzle candidate for model uniqueness and step-by-step solvability without guessing from initial cards to completion.
- **New Dual-Theme System (Light / Dark / System)**: Added soft white/grey Light mode and navy/slate Dark mode with dynamic live stylesheet switching (`Ctrl+Shift+D`), verified WCAG AA >= 4.5:1 contrast compliance, and no pure white surfaces.
- **Card Clues & Fixed Speed**: Character cards display clues directly beneath portraits across all board densities; auto-solve animation delay is standardized to 250 ms.
<!-- END GRIDUCTIVE GUI -->
