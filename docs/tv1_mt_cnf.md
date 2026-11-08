# TV1 — Dương Phan Minh Trí (24120470) | Logic & CNF Lead

- **Git Branch:** `feature/logic-cnf`
- **Vai trò tổng quát:** Nhóm trưởng & Kiến trúc sư biểu diễn Logic (Propositional Logic & CNF Encoding).
- **Trách nhiệm xuyên suốt đồ án:**
  - **Code:** Thiết kế ánh xạ biến tất định (`VarManager`), bộ mã hóa CNF tự động (`CNFEncoder`) cho 6 manh mối cốt lõi và cùng TV2 phát triển 2 manh mối mở rộng (Extensions), cài đặt `DirectSemanticEvaluator` kiểm chứng chéo, và thống kê số lượng biến/mệnh đề.
  - **Báo cáo (LaTeX):** Phụ trách **Mục 2** (_Mô hình hóa bài toán_) và **Mục 3** (_Mã hóa CNF — dẫn xuất toán học chi tiết cho manh mối nhị phân & đếm số lượng_).
  - **Điều phối:** Review PR, chốt interface giữa các module và đảm bảo tiến độ Code Freeze vào cuối Phase 2.

---

<!-- ====================================================================== -->
<!-- CẬP NHẬT PHASE MỚI Ở NGAY BÊN DƯỚI DÒNG NÀY (TOP-DOWN)                -->
<!-- Khi sang Phase mới, thêm `---` và `## Phase X` ở phía trên Phase cũ    -->
<!-- Không xóa comment này                                                  -->
<!-- ====================================================================== -->

## Phase 1: Nền tảng Biểu diễn Logic, 6 Core Clues & Semantic Evaluator

- **Deadline:** **Thứ Bảy, 14/11/2026 — 23:59** _(Chốt tiến độ T7 hàng tuần)_
- **Mục tiêu Phase 1:** Xây dựng hoàn chỉnh tầng Logic (`src/logic/`) độc lập với Game Engine và GUI, đảm bảo mọi mẫu manh mối cốt lõi đều được mã hóa chính xác sang CNF chuẩn DIMACS và được kiểm chứng bằng bảng chân trị / Direct Semantic Evaluator.

### 1. Các file liên quan trong Phase 1

- `src/logic/var_manager.py` — Quản lý ánh xạ biến chính $C_i$ và cấp phát biến phụ trợ.
- `src/logic/cnf_encoder.py` — Mã hóa 6 manh mối cốt lõi & xây dựng $KB_t$.
- `src/logic/semantic_evaluator.py` — Hàm đánh giá ngữ nghĩa trực tiếp (không qua CNF).
- `tests/test_encoder.py` — Bộ unit test kiểm chứng toàn bộ các case mã hóa và biên.

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Quản lý biến tất định (`var_manager.py`)

- **Ánh xạ chính:** Quy ước tất định theo thứ tự _row-major_ (từ trên xuống dưới: hàng $1 \dots N$, từ trái sang phải: cột $A, B, \dots$):
  $$\text{Index}(r, c) = (r - 1) \times N + \text{ColIdx}(c) \in \{1, 2, \dots, N^2\}$$
  Ví dụ lưới $3\times3$: `A1 -> 1, B1 -> 2, C1 -> 3, A2 -> 4, ..., C3 -> 9`.
- **Biến phụ trợ (Auxiliary Variables):** Bắt buộc tách biệt khỏi biến chính, bắt đầu đánh số từ $N^2 + 1$ trở lên (`allocate_aux_var()`).
- **Thống kê:** `stats()` phải trả về chính xác số `primary_vars` ($N^2$) và `aux_vars` đã cấp phát.

#### B. Bộ mã hóa CNF 6 manh mối cốt lõi (`cnf_encoder.py`)

1. **Validate tham số:** Kiểm tra $0 \le k \le |R|$, vùng $R$ không rỗng (hoặc xử lý biên an toàn), tọa độ hợp lệ. Báo lỗi `ValueError` rõ ràng nếu dữ liệu manh mối sai chuẩn.
2. **Mã hóa từng mẫu (theo chuẩn `list[list[int]]`):**
   - `FACT`: `[[var]]` (CRIMINAL) hoặc `[[-var]]` (INNOCENT).
   - `SAME(i, j)` ($C_i \leftrightarrow C_j$): `[[-i, j], [i, -j]]`.
   - `DIFFERENT(i, j)` ($C_i \oplus C_j$): `[[i, j], [-i, -j]]`.
   - `AT_LEAST(k, R)`: Với $|R| = m \le 8$, dùng **Direct Binomial Encoding**: với mọi tập con $S \subseteq R$ kích thước $m - k + 1$, tạo clause gồm các literal dương $\bigvee_{x \in S} x$.
     - _Trường hợp biên:_ $k = 0 \implies$ luôn đúng (`[]` — không cần thêm mệnh đề); $k = m \implies$ $m$ unit clauses dương `[[x] for x in R]`.
   - `AT_MOST(k, R)`: Với mọi tập con $S \subseteq R$ kích thước $k + 1$, tạo clause gồm các literal âm $\bigvee_{x \in S} \neg x$.
     - _Trường hợp biên:_ $k = m \implies$ luôn đúng (`[]`); $k = 0$ (hoặc từ khóa `NO`) $\implies$ $m$ unit clauses âm `[[-x] for x in R]`.
   - `EXACTLY(k, R)`: Kết hợp mệnh đề của `AT_LEAST(k, R)` và `AT_MOST(k, R)`.
3. **Xây dựng $KB_t$ (`build_kb`):**
   - Ghép CNF của **chỉ** các manh mối đã hé lộ (`revealed_clues`) và unit clauses của các phán đoán đã chứng minh (`proved_verdicts`).
   - Tuyệt đối không nhận dữ liệu bí mật hay thẻ chưa lật.

#### C. Direct Semantic Evaluator (`semantic_evaluator.py`)

- Nhận vào một phép gán hoàn chỉnh `assignment: dict[str, bool]` (tọa độ $\to$ `True/False` tương ứng Criminal/Innocent) và trực tiếp tính kết quả `True/False` cho cả 6 loại manh mối mà không qua bước CNF.
- Dùng `itertools.product([False, True], repeat=m)` trong `tests/test_encoder.py` để chứng minh: với mọi phép gán trên vùng kích thước $m \le 8$, phép gán thỏa mãn bộ CNF $\iff$ `DirectSemanticEvaluator.evaluate(...) == True`.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình? (Cần nhắc ai?):**
  - **TV5 (Lê Tấn Dũng):** TV1 cần cấu trúc JSON schema của các trường `clue["type"]` và `clue["params"]` để viết hàm `encode_clue`.
  - 👉 **Hành động:** Nếu đến **23:59 Thứ Hai, 09/11** mà TV5 chưa gửi draft `docs/puzzle_schema.md`, TV1 cần chủ động hối TV5 chốt schema ngay để không bị chậm tiến độ code.
- ⚠️ **Mình có đang block ai không?:**
  - Trong **Phase 1:** TV1 **KHÔNG block ai** vì TV3 và TV4 làm việc trên Board & Mock UI độc lập, còn TV2 test solver độc lập.
  - Sang **Phase 2 (Ngày 15/11):** TV1 sẽ là **BLOCKER LỚN của TV3 (Phạm Anh Tuấn)** vì `LogicAgent` cần gọi `CNFEncoder.build_kb(...)` để chạy suy luận. Nếu TV1 trễ hạn T7 14/11, TV3 sẽ không thể làm việc ở Phase 2!
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV1 **chỉ tạo và sửa** các file trong `src/logic/` và `tests/test_encoder.py`.
  - Tuyệt đối không chạm vào `src/solver/` (của TV2) hay `src/engine/` (của TV3).

---

### 4. Checklist hoàn thành Phase 1

- [ ] Nhắc TV5 và cùng TV3 chốt chuẩn JSON Schema cho `clue` và `region` (Hạn chót: Thứ Hai, 09/11).
- [ ] Cài đặt xong `VarManager` (ánh xạ 2 chiều `coord <-> var_id`, tách biệt biến phụ trợ, thống kê stats).
- [ ] Cài đặt xong `CNFEncoder` cho đủ 6 mẫu cốt lõi (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`, hỗ trợ từ khóa `NO` và xử lý edge cases $k=0, k=m$).
- [ ] Cài đặt `encode_verdict` và `build_kb` đúng giao thức chỉ nhận tri thức công khai.
- [ ] Cài đặt xong `DirectSemanticEvaluator` cho cả 6 mẫu cốt lõi.
- [ ] Viết bộ unit test `tests/test_encoder.py` kiểm tra vét cạn bảng chân trị trên tất cả các kích thước vùng $m \in [1..8]$ và đảm bảo `pytest` pass 100%.
- [ ] Tạo Pull Request từ `feature/logic-cnf` vào `develop` trước **23:59 Thứ Bảy, 14/11/2026**.
