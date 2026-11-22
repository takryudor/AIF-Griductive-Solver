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

## Phase 2: Manh mối Mở rộng (Extensions), Tích hợp Logic KB & Viết Báo cáo Mục 2–3

- **Deadline:** **Thứ Bảy, 21/11/2026 — 23:59** _(CODE FREEZE TOÀN BỘ DỰ ÁN)_
- **Mục tiêu Phase 2:** Hoàn thiện bộ mã hóa 2 manh mối mở rộng (`PARITY` và `COMPARE_COUNT`), mở rộng `DirectSemanticEvaluator` và unit test kiểm chứng chéo 100%, hỗ trợ TV3 tích hợp `build_kb` vào vòng lặp `LogicAgent`, đồng thời hoàn thành dự thảo Báo cáo LaTeX Mục 2 (Mô hình hóa) và Mục 3 (Mã hóa CNF).

### 1. Các file liên quan trong Phase 2

- `src/logic/coords.py` — Module phân giải tọa độ lưới $N \times N$ tự chứa (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`), giới hạn $\le 8$ ô, loại bỏ hoàn toàn phụ thuộc ngược vào engine.
- `src/logic/var_manager.py` — Bổ sung `reset_auxiliary_variables()` để tái thiết lập chỉ số biến phụ trợ tất định khi xây dựng $KB_t$.
- `src/logic/cnf_encoder.py` — Bổ sung mã hóa 2 manh mối `PARITY` và `COMPARE_COUNT`.
- `src/logic/semantic_evaluator.py` — Bổ sung thẩm định chân trị trực tiếp cho 2 manh mối mở rộng.
- `tests/test_encoder.py` — Bổ sung test cases kiểm chứng chéo toàn diện cho 2 extensions.
- Báo cáo LaTeX (trên Prism): `content/02_mo_hinh_hoa.tex` — Soạn thảo Mục 2.
- Báo cáo LaTeX (trên Prism): `content/03_ma_hoa_cnf.tex` — Soạn thảo Mục 3.

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Cài đặt 2 Manh mối Mở rộng (Extensions)

1. **Extension 1: `PARITY(region, parity)`**
   - `parity in {"EVEN", "ODD"}`: Số lượng Criminal trong vùng là Chẵn hoặc Lẻ.
   - **Giới hạn bắt buộc:** $|R| \le 8$ theo [schema dùng chung](context/puzzle_schema.md), mục 6. Vùng vượt giới hạn phải bị từ chối bằng `ValueError` trước khi mã hóa hoặc đánh giá ngữ nghĩa.
   - **Mã hóa CNF:** Với vùng kích thước nhỏ $|R| \le 8$, có thể dùng Direct Parity Encoding (loại bỏ các phép gán có parity trái ngược, hoặc phân tách chẵn/lẻ bằng các mệnh đề tổ hợp).
   - Đảm bảo xử lý an toàn các trường hợp biên ($|R| = 0$, $|R| = 1$, parity chẵn khi 0 criminal).
2. **Extension 2: `COMPARE_COUNT(region_1, op, region_2)`**
   - `op in {"<", ">", "="}`: So sánh số tội phạm giữa hai vùng $R_1$ và $R_2$.
   - **Giới hạn bắt buộc:** Mỗi vùng có tối đa 8 ô; kiểm tra riêng $R_1$, $R_2$, không giới hạn hợp hai vùng ở 8 ô. Vùng vượt giới hạn phải bị từ chối bằng `ValueError` trước khi mã hóa hoặc đánh giá ngữ nghĩa.
   - **Mã hóa CNF:** Với $|R_1|, |R_2| \le 8$, duyệt qua các cặp $(k_1, k_2)$ vi phạm điều kiện $(k_1 \text{ op } k_2)$ để sinh mệnh đề cấm $\neg (C(R_1) = k_1 \land C(R_2) = k_2)$.
   - Đảm bảo xử lý đúng khi hai vùng có ô giao nhau.

#### B. Direct Semantic Evaluator & Cross-Validation

- Cập nhật `DirectSemanticEvaluator.evaluate_clue` để tính chân trị trực tiếp cho `PARITY` và `COMPARE_COUNT`.
- Trong `tests/test_encoder.py`: Viết exhaustive test kiểm tra mọi phép gán Boolean trên các vùng mẫu, khẳng định phép gán thỏa mãn CNF $\iff$ thỏa mãn Semantic Evaluator.
- Bổ sung test biên kích thước 0, 1, 8, 9 ô cho extensions; `COMPARE_COUNT` chấp nhận hai vùng 8 ô không giao nhau và từ chối nếu một trong hai vùng có 9 ô. Không giảm số ô của vùng theo số thân phận đã biết.

#### C. Hỗ trợ Tích hợp LogicAgent (TV3)

- Phối hợp với TV3 đảm bảo hàm `CNFEncoder.build_kb(revealed_clues, proved_verdicts)` hoạt động ổn định, hiệu năng cao khi được gọi lặp lại liên tục trong No-guess loop của `LogicAgent`.

#### D. Soạn thảo Báo cáo LaTeX (Mục 2 & Mục 3)

- Chuyển tải nội dung giải trình Logic vào các file `.tex` trên trang Prism (`content/02_mo_hinh_hoa.tex` và `content/03_ma_hoa_cnf.tex`):
  - **Mục 2:** Định nghĩa biến mệnh đề $C_i$, tính tất định Row-major, quy tắc an toàn Zero-knowledge và giao thức mở thẻ $KB_t$.
  - **Mục 3:** Trình bày dẫn xuất toán học chi tiết cho ít nhất 1 manh mối nhị phân (`SAME` / `DIFFERENT`) và 1 manh mối đếm số lượng (`EXACTLY` / `AT_LEAST` / `AT_MOST`), kèm công thức cho 2 Extensions.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình?:**
  - **TV5 (Lê Tấn Dũng):** Quy ước chuẩn JSON của `PARITY` và `COMPARE_COUNT` đã được đặc tả trong [schema dùng chung](context/puzzle_schema.md), mục 6. TV1 triển khai theo các tên trường và quy tắc vùng tại đó.
- ⚠️ **Mình có đang block ai không?:**
  - **TV3 (Phạm Anh Tuấn):** TV1 cần đảm bảo `build_kb` và `var_manager` giữ vững tính tương thích ngược để TV3 hoàn thiện `LogicAgent`.
  - **TV4 (Võ Nguyễn Việt Hoàng):** Cần quy ước định dạng vùng của `COMPARE_COUNT` để TV4 cập nhật highlight 2 màu trên GUI.
- 🛡️ **Quy tắc cô lập vùng code:**
  - TV1 tiếp tục làm việc trong `src/logic/`, `tests/test_encoder.py`, và các file LaTeX Mục 2 & 3.

---

### 4. Checklist hoàn thành Phase 2

- [x] Cài đặt xong mã hóa CNF cho `PARITY` trong `cnf_encoder.py`.
- [x] Cài đặt xong mã hóa CNF cho `COMPARE_COUNT` trong `cnf_encoder.py`.
- [x] Cập nhật `semantic_evaluator.py` thẩm định trực tiếp `PARITY` và `COMPARE_COUNT`.
- [x] Bổ sung unit tests và cross-validation trong `tests/test_encoder.py` pass 100%.
- [x] Kiểm tra tương thích với `LogicAgent` của TV3 khi chạy suy luận giải câu đố.
- [ ] Hoàn thành dự thảo Mục 2 và Mục 3 trong Báo cáo LaTeX trên trang Prism (`content/02_mo_hinh_hoa.tex`, `content/03_ma_hoa_cnf.tex`).

> 💡 **Nhắc nhở:** Sau khi hoàn thành toàn bộ checklist trên, tiến hành tạo Pull Request từ `feature/logic-cnf` vào `develop` để chốt Code Freeze trước **23:59 Thứ Bảy, 21/11/2026**.

---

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
  - 👉 **Hành động:** Nếu đến **23:59 Thứ Hai, 09/11** mà TV5 chưa gửi draft [docs/context/puzzle_schema.md](context/puzzle_schema.md), TV1 cần chủ động hối TV5 chốt schema ngay để không bị chậm tiến độ code.
- ⚠️ **Mình có đang block ai không?:**
  - Trong **Phase 1:** TV1 **KHÔNG block ai** vì TV3 và TV4 làm việc trên Board & Mock UI độc lập, còn TV2 test solver độc lập.
  - Sang **Phase 2 (Ngày 15/11):** TV1 sẽ là **BLOCKER LỚN của TV3 (Phạm Anh Tuấn)** vì `LogicAgent` cần gọi `CNFEncoder.build_kb(...)` để chạy suy luận. Nếu TV1 trễ hạn T7 14/11, TV3 sẽ không thể làm việc ở Phase 2!
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV1 **chỉ tạo và sửa** các file trong `src/logic/` và `tests/test_encoder.py`.
  - Tuyệt đối không chạm vào `src/solver/` (của TV2) hay `src/engine/` (của TV3).

---

### 4. Checklist hoàn thành Phase 1

- [x] Nhắc TV5 và cùng TV3 chốt chuẩn JSON Schema cho `clue` và `region` (Hạn chót: Thứ Hai, 09/11).
- [x] Cài đặt xong `VarManager` (ánh xạ 2 chiều `coord <-> var_id`, tách biệt biến phụ trợ, thống kê stats).
- [x] Cài đặt xong `CNFEncoder` cho đủ 6 mẫu cốt lõi (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`, hỗ trợ từ khóa `NO` và xử lý edge cases $k=0, k=m$).
- [x] Cài đặt `encode_verdict` và `build_kb` đúng giao thức chỉ nhận tri thức công khai.
- [x] Cài đặt xong `DirectSemanticEvaluator` cho cả 6 mẫu cốt lõi.
- [x] Viết bộ unit test `tests/test_encoder.py` kiểm tra vét cạn bảng chân trị trên tất cả các kích thước vùng $m \in [1..8]$ và đảm bảo `pytest` pass 100%.

> 💡 **Ghi chú:** Đã hoàn tất merge PR #6 vào `develop`.
