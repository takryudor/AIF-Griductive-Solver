# TV2 — Võ Lân Tuấn (24120240) | DPLL SAT Solver Specialist

- **Git Branch:** `feature/dpll-solver`
- **Vai trò tổng quát:** Kỹ sư thiết kế & tối ưu hóa Bộ giải DPLL SAT Solver tự cài đặt.
- **Trách nhiệm xuyên suốt đồ án:**
  - **Code:** Tự cài đặt thuật toán DPLL SAT Solver từ đầu (Phase 1), bổ sung tối ưu hóa / heuristic phân nhánh nâng cao và phối hợp cùng TV1 cài đặt 2 manh mối mở rộng (Extensions) ở Phase 2.
  - **Báo cáo (LaTeX):** Phụ trách **Mục 4 (Phần DPLL SAT Solver)** — trình bày giả mã, cấu trúc dữ liệu, cơ chế quay lui, thu thập metrics và phân tích độ phức tạp.

---

<!-- ====================================================================== -->
<!-- CẬP NHẬT PHASE MỚI Ở NGAY BÊN DƯỚI DÒNG NÀY (TOP-DOWN)                -->
<!-- Khi sang Phase mới, thêm `---` và `## Phase X` ở phía trên Phase cũ    -->
<!-- Không xóa comment này                                                  -->
<!-- ====================================================================== -->

## Phase 2: Tối ưu hóa Bộ giải DPLL (Branching Heuristics), Hỗ trợ Extensions & Viết Báo cáo Mục 4

- **Deadline:** **Thứ Bảy, 21/11/2026 — 23:59** _(CODE FREEZE TOÀN BỘ DỰ ÁN)_
- **Mục tiêu Phase 2:** Nâng cấp bộ giải `DPLLSolver` với heuristic phân nhánh nâng cao (như DLIS hoặc MOM) để tối ưu hóa hiệu năng giải các câu đố kích thước lớn ($4\times4, 5\times5$), phối hợp cùng TV1 đánh giá hiệu năng giải câu đố chứa Extensions, và hoàn thành phần DPLL Solver trong Báo cáo LaTeX Mục 4.

### 1. Các file liên quan trong Phase 2

- `src/solver/dpll.py` — Bổ sung heuristic phân nhánh nâng cao (có cờ bật/tắt để so sánh) và tinh chỉnh tối ưu hóa.
- `tests/test_dpll.py` — Viết benchmark / unit test so sánh giữa chọn biến cơ bản (ID nhỏ nhất) và heuristic nâng cao.
- Báo cáo LaTeX (trên Prism): `content/04_thuat_toan.tex` — Soạn thảo phần DPLL SAT Solver trong Mục 4.

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Cải tiến Heuristic Phân nhánh (Branching Heuristics)

1. **Heuristic mặc định (Default):** Giữ nguyên chọn biến chưa gán có ID nhỏ nhất (`min(unassigned_vars)`) để đảm bảo tính tất định và khả năng tái lập 100%.
2. **Heuristic nâng cao (Advanced):** Cài đặt thêm ít nhất một heuristic thông minh:
   - **DLIS (Dynamic Largest Individual Sum):** Đếm tần suất xuất hiện của các literal trong các mệnh đề chưa thỏa mãn, chọn biến/literal xuất hiện nhiều nhất để phân nhánh.
   - Hoặc **MOM (Maximum Occurrences in clauses of Minimum size):** Ưu tiên các biến xuất hiện trong các mệnh đề có kích thước ngắn nhất để nhanh chóng kích hoạt Unit Propagation hoặc phát hiện xung đột sớm.
3. **Interface linh hoạt:** Cho phép cấu hình qua tham số `heuristic: str = "default"` (hoặc `"dlis"` / `"mom"`) trong `DPLLSolver.solve(...)` hoặc constructor `DPLLSolver(heuristic=...)`.

#### B. Phối hợp Đánh giá Hiệu năng Extensions

- Phối hợp cùng TV1 chạy thử các công thức CNF sinh ra từ `PARITY` và `COMPARE_COUNT`.
- Ghi nhận và theo dõi xem các mệnh đề mới có làm bùng nổ số lượng backtracks hay không, đề xuất tinh chỉnh nếu cần.

#### C. Soạn thảo Báo cáo LaTeX (Mục 4 — Phần DPLL)

- Trình bày cấu trúc thuật toán DPLL: giả mã, lưu đồ, cơ chế Unit Propagation và Conflict Detection.
- Phân tích cơ chế đếm metrics (`decisions`, `propagations`, `backtracks`, `runtime_ms`).
- So sánh định lượng giữa heuristic cơ bản và heuristic nâng cao (bảng số liệu số decisions/backtracks giảm được).

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình?:**
  - **TV1 (Dương Phan Minh Trí):** Cung cấp các công thức CNF từ 2 Extensions để TV2 kiểm thử hiệu năng.
- ⚠️ **Mình có đang block ai không?:**
  - **TV3 (Phạm Anh Tuấn):** TV3 phụ thuộc vào `DPLLSolver.solve` để chạy `LogicAgent`. Đảm bảo mọi nâng cấp heuristic không làm thay đổi định dạng kết quả trả về `SolveResult`.
  - **TV5 (Lê Tấn Dũng):** TV5 cần metrics chuẩn xác từ `DPLLSolver` để chạy benchmark tự động.
- 🛡️ **Quy tắc cô lập vùng code:**
  - TV2 tiếp tục làm việc trong `src/solver/dpll.py`, `tests/test_dpll.py` và file LaTeX Mục 4.

---

### 4. Checklist hoàn thành Phase 2

> DLIS: đếm literal trong CNF đã rút gọn; hòa chọn ID nhỏ nhất, ưu tiên literal dương, thử dấu được chọn trước. `DPLLSolver(heuristic="dlis")`; mặc định giữ baseline. Test so sánh và đối chiếu vét cạn có trong `tests/test_dpll.py`. Ngày 23/11: môi trường ảo cài requirements.txt; toàn bộ 219 test pass. Phối hợp TV1 và báo cáo Prism chưa xác nhận.

- [x] Cài đặt ít nhất một heuristic phân nhánh nâng cao (DLIS hoặc MOM) trong `src/solver/dpll.py`.
- [x] Viết test so sánh hiệu năng (số decisions/backtracks) giữa heuristic cơ bản và heuristic nâng cao trong `tests/test_dpll.py`.
- [x] Đảm bảo 100% unit tests của dự án đều pass, không làm gãy interface của `solve()`.
- [ ] Phối hợp cùng TV1 đánh giá thời gian giải trên các câu đố chứa Extensions.
- [ ] Hoàn thành phần DPLL Solver trên trang Prism (`content/04_thuat_toan.tex`).

> 💡 **Nhắc nhở:** Sau khi hoàn thành toàn bộ checklist trên, tiến hành tạo Pull Request từ `feature/dpll-solver` vào `develop` để chốt Code Freeze trước **23:59 Thứ Bảy, 21/11/2026**.

---

## Phase 1: Cài đặt Bộ giải DPLL SAT Solver cốt lõi & Metrics Tracker

- **Deadline:** **Thứ Bảy, 14/11/2026 — 23:59** _(Chốt tiến độ T7 hàng tuần)_
- **Mục tiêu Phase 1:** Hoàn thành bộ giải `DPLLSolver` chuẩn xác 100%, không dùng bất kỳ thư viện SAT ngoài nào, thu thập đầy đủ 4 thông số đo lường (`decisions`, `propagations`, `backtracks`, `runtime_ms`), pass toàn bộ unit test SAT/UNSAT độc lập.

### 1. Các file liên quan trong Phase 1

- `src/solver/dpll.py` — Cài đặt `DPLLSolver`, `DPLLMetrics`, `SolveResult`.
- `tests/test_dpll.py` — Bộ kiểm thử thuật toán DPLL (cơ bản, quay lui, trường hợp biên, benchmark nhỏ).

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Chuẩn giao tiếp đầu vào / đầu ra (`dpll.py`)

- **Đầu vào:** `formula: list[list[int]]`, `num_vars: int` (biểu diễn chuẩn DIMACS: số dương $x$ là $X$, số âm $-x$ là $\neg X$).
- **Đầu ra:** `SolveResult(status, model, metrics)`:
  - `status`: `"SAT"` hoặc `"UNSAT"`.
  - `model`: `dict[int, bool]` gán đầy đủ giá trị cho mọi biến từ `1` đến `num_vars` khi `"SAT"` (các biến tự do không xuất hiện trong công thức còn lại có thể gán mặc định `False` để đảm bảo model hoàn chỉnh), hoặc `{}` khi `"UNSAT"`.
  - `metrics`: `DPLLMetrics(decisions, propagations, backtracks, runtime_ms)`.

#### B. 4 Cơ chế bắt buộc của DPLL

1. **Lan truyền đơn vị (`unit_propagate`):**
   - Tìm mệnh đề đơn vị (chỉ còn đúng 1 literal chưa gán giá trị).
   - Gán giá trị ép buộc cho biến đó, loại bỏ các mệnh đề đã thỏa mãn (chứa literal mang giá trị True), và xóa literal đối nghịch ra khỏi các mệnh đề còn lại.
   - Lặp lại vòng lặp lan truyền cho đến khi không còn unit clause nào hoặc phát hiện xung đột.
   - Mỗi lần gán một biến do unit propagation, tăng `metrics.propagations += 1`.
2. **Phát hiện xung đột (`conflict_detect`):**
   - Ngay khi một mệnh đề bị rút gọn thành rỗng `[]` (tất cả literals trong mệnh đề đều đã nhận giá trị False), lập tức báo xung đột (`CONFLICT`) và trả về `UNSAT` ở nhánh hiện tại.
   - Chú ý: Nếu đầu vào `formula` ban đầu đã chứa sẵn `[]` thì lập tức trả về `UNSAT`. Nếu `formula == []` (0 mệnh đề) thì trả về `SAT`.
3. **Chọn biến tất định (`select_variable`):**
   - Để đảm bảo tính tái lập kết quả (_reproducibility_) theo yêu cầu đề bài, ở phiên bản chuẩn bắt buộc chọn biến chưa được gán có **ID nhỏ nhất** (`min(unassigned_vars)`).
   - Mỗi lần phân nhánh cho biến chưa gán, tăng `metrics.decisions += 1`.
4. **Nhánh đệ quy và quay lui (`_dpll`):**
   - Thử nhánh `var = True`, nếu kết quả trả về `"SAT"` thì return ngay model.
   - Nếu nhánh `True` bị `"UNSAT"`, tăng `metrics.backtracks += 1`, sau đó thử nhánh `var = False`.
   - Nếu cả hai nhánh đều `"UNSAT"`, tăng `metrics.backtracks += 1` (khi quay lui khỏi conflict) hoặc thống nhất quy ước đếm backtrack nhất quán ở node lá conflict / node quay lui và ghi chú rõ quy ước đó.

#### C. Lưu ý kỹ thuật quan trọng (Tránh bug phổ biến)

- **Không làm thay đổi (mutate) `formula` gốc:** Khi đệ quy hoặc rút gọn mệnh đề, hãy tạo bản sao mới (`[c[:] for c in ...]` hoặc lọc comprehension tạo list mới) ở mỗi bước gán, hoặc dùng kiến trúc trail/undo cẩn thận. Với lưới $3\times3$ tới $5\times5$ (dưới 250 clauses), lọc comprehension tạo formula mới khi rút gọn rất sạch và dễ debug, ít rủi ro sai tham chiếu.
- **Đo thời gian chính xác:** Dùng `time.perf_counter()` tính bằng mili-giây (`(end - start) * 1000.0`).
- **Xử lý biến trùng / mệnh đề trùng / literal đối nghịch trong cùng 1 mệnh đề:** Kiểm tra cẩn thận nếu đầu vào có mệnh đề chứa cả `x` và `-x` (tautology) hoặc có sẵn unit clause lặp nhiều lần.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình?:**
  - **HOÀN TOÀN KHÔNG CÓ AI!**
  - DPLL Solver làm việc độc lập 100% trên chuẩn DIMACS `list[list[int]]`, không phụ thuộc vào Griductive, không phụ thuộc vào JSON hay Game Engine. TV2 có thể code và test ngay từ giờ phút đầu tiên mà không cần chờ ai.
- ⚠️ **Mình có đang block ai không?:**
  - Trong **Phase 1:** TV2 **không block ai** vì TV1 test bằng bảng chân trị, TV3 test Board/Engine bằng mock, TV4 test UI bằng mock.
  - Sang **Phase 2 (Sáng Chủ Nhật 15/11):** TV2 là **BLOCKER TỐI QUAN TRỌNG CỦA TV3 (Phạm Anh Tuấn)**!
  - 👉 **Cảnh báo tiến độ:** `LogicAgent` của TV3 cần gọi `DPLLSolver.solve(...)` để chạy mọi phép suy luận Entailment ($KB \land \neg C_i \to \text{UNSAT}$) và Uniqueness check. Nếu `DPLLSolver` bị trễ hạn T7 14/11 hoặc chạy sai kết quả, **toàn bộ Phase 2 của nhóm sẽ bị tê liệt**. Do đó, TV2 cần hoàn thành và tự test thật kỹ càng trước hạn chót.
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV2 **chỉ làm việc duy nhất** trong thư mục `src/solver/` và file `tests/test_dpll.py`.
  - Tuyệt đối không chỉnh sửa code trong `src/logic/` hay `src/engine/`.

---

### 4. Checklist hoàn thành Phase 1

- [x] Cài đặt hàm `simplify_formula` / `unit_propagate` chính xác, không làm biến đổi dữ liệu đầu vào gốc.
- [x] Cài đặt phát hiện xung đột (empty clause `[]`) và điều kiện dừng (`formula == []`).
- [x] Cài đặt chọn biến tất định theo ID tăng dần và phân nhánh đệ quy + quay lui.
- [x] Tích hợp bộ đếm `DPLLMetrics` (`decisions`, `propagations`, `backtracks`, `runtime_ms`).
- [x] Đảm bảo `model` trả về khi `SAT` là phép gán **hoàn chỉnh** cho tất cả biến `1..num_vars` và thỏa mãn 100% các mệnh đề gốc.
- [x] Viết đầy đủ unit test trong `tests/test_dpll.py`:
  - Công thức rỗng (`[]`) $\to$ SAT; công thức chứa clause rỗng (`[[]]`) $\to$ UNSAT.
  - Test giải hoàn toàn bằng Unit Propagation (`decisions == 0`).
  - Test bắt buộc phải phân nhánh và quay lui (`backtracks > 0`), ví dụ bài toán 3-SAT nhỏ hoặc Pigeonhole Principle (PHP 3-2 / 4-3 là UNSAT).
  - Kiểm tra `pytest` pass 100%.

> 💡 **Ghi chú:** Đã hoàn tất merge PR #7 vào `develop`.

> **Bằng chứng triển khai (12/11/2026):** `DPLLSolver` đã được cài đặt trong
> `src/solver/dpll.py`; bộ test TV2 bao phủ công thức rỗng, clause rỗng,
> unit propagation, branching/backtracking, UNSAT, model đầy đủ, bảo toàn
> input, tautology/literal trùng và input DIMACS không hợp lệ. Đã kiểm tra
> biên dịch Python và đối chiếu ngẫu nhiên vét cạn với các công thức nhỏ.
> Môi trường hiện tại chưa cài `pytest`, nên lệnh `pytest -q` cần được chạy
> lại sau khi cài dependency trong `requirements.txt`.
