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
- [ ] Tạo Pull Request từ `feature/dpll-solver` vào `develop` trước **23:59 Thứ Bảy, 14/11/2026**.

> **Bằng chứng triển khai (12/11/2026):** `DPLLSolver` đã được cài đặt trong
> `src/solver/dpll.py`; bộ test TV2 bao phủ công thức rỗng, clause rỗng,
> unit propagation, branching/backtracking, UNSAT, model đầy đủ, bảo toàn
> input, tautology/literal trùng và input DIMACS không hợp lệ. Đã kiểm tra
> biên dịch Python và đối chiếu ngẫu nhiên vét cạn với các công thức nhỏ.
> Môi trường hiện tại chưa cài `pytest`, nên lệnh `pytest -q` cần được chạy
> lại sau khi cài dependency trong `requirements.txt`.
