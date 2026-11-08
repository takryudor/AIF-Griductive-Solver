# TV3 — Phạm Anh Tuấn (24120238) | Engine & Deductive Agent

- **Git Branch:** `feature/agent-engine`
- **Vai trò tổng quát:** Kiến trúc sư Game Engine & Bộ não Suy luận (Deductive Logic Agent).
- **Trách nhiệm xuyên suốt đồ án:**
  - **Code:** Xây dựng mô hình bàn cờ (`Board`), hệ thống quản lý trạng thái ẩn/công khai (`GameEngine`) ở Phase 1; xây dựng `LogicAgent` (vòng lặp không đoán, entailment check, uniqueness check, hint, deduction trace) ở Phase 2.
  - **Báo cáo (LaTeX):** Phụ trách **Mục 4 (Phần Kiến trúc phân tách trách nhiệm, Entailment, Uniqueness Check & Deduction Loop)** và cung cấp Deduction Trace mẫu cho Phụ lục.

---

<!-- ====================================================================== -->
<!-- CẬP NHẬT PHASE MỚI Ở NGAY BÊN DƯỚI DÒNG NÀY (TOP-DOWN)                -->
<!-- Khi sang Phase mới, thêm `---` và `## Phase X` ở phía trên Phase cũ    -->
<!-- Không xóa comment này                                                  -->
<!-- ====================================================================== -->

## Phase 1: Xây dựng Board Model, Region Resolver & Game Engine

- **Deadline:** **Thứ Bảy, 14/11/2026 — 23:59** _(Chốt tiến độ T7 hàng tuần)_
- **Mục tiêu Phase 1:** Xây dựng xong `Board` và `GameEngine` tuân thủ nghiêm ngặt quy tắc **tách biệt tri thức ẩn và tri thức công khai**, hỗ trợ trích xuất chuẩn xác 4 loại vùng (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`) và sẵn sàng làm nền cho `LogicAgent` và `GUI` ở Phase 2.

### 1. Các file liên quan trong Phase 1

- `src/engine/board.py` — Lớp `Cell`, `Board`, hàm đọc JSON, hàm truy xuất tọa độ và tính các vùng.
- `src/engine/game_engine.py` — Lớp `GameEngine` quản lý vòng đời trò chơi, trạng thái thẻ bài Úp/Mở, bảo mật dữ liệu ẩn.
- `tests/test_engine.py` — Bộ kiểm thử cho `Board`, `get_region_cells` (góc/biên/giữa) và `GameEngine`.

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Thiết kế `Board` & Truy xuất Vùng (`board.py`)

1. **Quy ước tọa độ:**
   - Lưới kích thước $N \times N$ ($N \in \{3, 4, 5\}$).
   - Hàng đánh số $1 \dots N$ từ trên xuống; Cột đánh chữ cái $A, B, C, \dots$ từ trái sang phải (`C2` = cột C, hàng 2).
   - `get_all_coords()` bắt buộc trả về theo thứ tự tất định _row-major_: `['A1', 'B1', 'C1', 'A2', ...]`.
2. **Hỗ trợ đầy đủ 4 loại Vùng bắt buộc (`get_region_cells`):**
   - `ROW`: Toàn bộ $N$ ô thuộc hàng chỉ định (vd: hàng `1` $\to$ `['A1', 'B1', 'C1']`).
   - `COL`: Toàn bộ $N$ ô thuộc cột chỉ định (vd: cột `B` $\to$ `['B1', 'B2', 'B3']`).
   - `NEIGHBORS`: Tối đa 8 ô kề ngang, dọc, chéo xung quanh `target_coord` (hoặc `anchor_coord`), **không bao gồm chính ô đó**.
     - _Chú ý kiểm thử kỹ các trường hợp biên:_ ô góc có 3 láng giềng, ô cạnh có 5 láng giềng, ô giữa có 8 láng giềng.
   - `EXPLICIT`: Danh sách tọa độ chỉ định tường minh trong manh mối (kiểm tra tính hợp lệ của từng tọa độ nằm trong bàn cờ).

#### B. Thiết kế `GameEngine` & Quy tắc Bảo mật (`game_engine.py`)

1. **Bảo mật dữ liệu ẩn (Rất quan trọng — tiêu chí chấm điểm nặng):**
   - Toàn bộ `secret_role` (`CRIMINAL`/`INNOCENT`) và `clue` của các thẻ chưa lật chỉ được lưu trong thuộc tính private (`self._board`, `self._cells`).
   - Phương thức `get_public_state()` chỉ được phép trả về:
     - Kích thước lưới `size`.
     - Danh sách các ô: với ô **đã lật (`is_revealed=True`)** mới được lộ `role_verdict` (Criminal/Innocent) và `clue`; với ô **chưa lật (`is_revealed=False`)** chỉ trả về `coord`, `name`, `occupation/role`, và `is_revealed=False` (tuyệt đối để `verdict=None`, `clue=None`).
2. **Quản lý trạng thái mở thẻ:**
   - Khi khởi tạo (`__init__`), các ô có `is_revealed_initially == True` tạo thành trạng thái $KB_0$.
   - `apply_proved_verdict(coord, verdict)`: Chỉ được gọi sau khi phán đoán đã được chứng minh logic. Lật thẻ (`is_revealed = True`), đối chiếu với `secret_role` (nếu lệch là có bug ở solver/puzzle -> raise exception cảnh báo), và trả về thông tin thẻ + manh mối mới được hé lộ.
   - Hỗ trợ `restart()` để đưa toàn bộ bàn cờ về trạng thái $KB_0$ ban đầu, và đếm xem bàn cờ đã giải xong hết chưa (`is_solved()`).

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình? (Cần nhắc ai?):**
  - **TV5 (Lê Tấn Dũng):** TV3 cần cấu trúc JSON schema của file puzzle để viết hàm `Board.from_json(path)`.
  - 👉 **Hành động:** Nếu đến **23:59 Thứ Hai, 09/11** TV5 chưa gửi draft schema và 1 puzzle mẫu, TV3 cần nhắc TV5 chốt ngay để có dữ liệu nạp vào `Board`.
- ⚠️ **Mình có đang block ai không?:**
  - **TV4 (Võ Nguyễn Việt Hoàng — GUI):** TV4 cần biết các hàm và format dữ liệu mà `GameEngine` sẽ trả về (như `get_public_state()`, `restart()`, `apply_proved_verdict()`).
  - 👉 **Hành động:** Trong 2 ngày đầu, TV3 hãy thống nhất với TV4 chữ ký của các hàm này để TV4 viết Mock UI mà không bị lệch interface khi ghép ở Phase 2.
  - Sang **Phase 2 (15/11):** TV3 sẽ là người chủ trì ghép `LogicAgent` vào `GameEngine` và `DPLLSolver`. Nếu `GameEngine` của TV3 xong đúng hạn T7 14/11, Phase 2 sẽ tích hợp rất nhanh.
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV3 **chỉ thao tác** trong `src/engine/` và `tests/test_engine.py`.
  - Không sửa vào `src/gui/` hay `src/solver/`.

---

### 4. Checklist hoàn thành Phase 1

- [ ] Nhắc TV5 và chốt chuẩn JSON Schema cho bàn cờ và manh mối (Hạn chót: Thứ Hai, 09/11).
- [ ] Thống nhất chữ ký các hàm của `GameEngine` với TV4 (GUI).
- [ ] Cài đặt lớp `Cell` và `Board`: đọc file JSON, validate kích thước & tọa độ hợp lệ.
- [ ] Cài đặt chuẩn xác `get_region_cells` cho cả 4 loại vùng (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`).
- [ ] Cài đặt `GameEngine`: khởi tạo $KB_0$, `get_public_state()`, `get_unrevealed_coords()`, `apply_proved_verdict()`, `restart()`, `is_solved()`.
- [ ] Đảm bảo `get_public_state()` **tuyệt đối không làm rò rỉ** thông tin thẻ đang úp.
- [ ] Viết bộ unit test `tests/test_engine.py` test kỹ số lượng láng giềng (góc=3, biên=5, giữa=8), test restart, test che giấu thông tin thẻ úp, đảm bảo `pytest` pass 100%.
- [ ] Tạo Pull Request từ `feature/agent-engine` vào `develop` trước **23:59 Thứ Bảy, 14/11/2026**.
