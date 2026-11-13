# TV5 — Lê Tấn Dũng (24120290) | QA, Data, Benchmark & Coordinator

- **Git Branch:** `feature/qa-experiments`
- **Vai trò tổng quát:** Kỹ sư Dữ liệu Puzzle, Kiểm thử Chất lượng (QA), Thực nghiệm (Benchmarking) & Điều phối Báo cáo PDF.
- **Trách nhiệm xuyên suốt đồ án:**
  - **Code & Data:** Chuẩn hóa cấu trúc dữ liệu câu đố JSON (`puzzle_schema`), xây dựng bộ puzzle chuẩn ($3\times3, 4\times4, 5\times5$), viết script kiểm tra schema và bộ script tự động chạy thực nghiệm đo metrics + xuất biểu đồ `matplotlib` (Phase 2–3).
  - **Báo cáo (LaTeX):** Phụ trách **Mục 1** (_Kế hoạch & Phân công_), **Mục 5** (_Thực nghiệm, Bảng số liệu & Phân tích_), **Phụ lục** (_Bảng số liệu chi tiết & Kê khai Generative AI_), và tổng hợp biên tập file `Report.pdf` cuối cùng.

---

<!-- ====================================================================== -->
<!-- CẬP NHẬT PHASE MỚI Ở NGAY BÊN DƯỚI DÒNG NÀY (TOP-DOWN)                -->
<!-- Khi sang Phase mới, thêm `---` và `## Phase X` ở phía trên Phase cũ    -->
<!-- Không xóa comment này                                                  -->
<!-- ====================================================================== -->

## Phase 2: Bộ Puzzle 5x5 & Extensions, Xây dựng Benchmark Tự động & Khởi động Báo cáo

- **Deadline:** **Thứ Bảy, 21/11/2026 — 23:59** _(CODE FREEZE TOÀN BỘ DỰ ÁN)_
- **Mục tiêu Phase 2:** Bổ sung bộ câu đố $5\times5$ (phục vụ stress test) và các câu đố chứa 2 manh mối mở rộng (`PARITY` và `COMPARE_COUNT`), xây dựng module thực nghiệm tự động `benchmark.py` thu thập đủ 6 chỉ số đo lường và vẽ đồ thị `matplotlib`, đồng thời khởi động soạn thảo Mục 1 (Kế hoạch & Phân công) và Mục 5 (Thực nghiệm) trong Báo cáo LaTeX.

### 1. Các file liên quan trong Phase 2

- `data/puzzles/5x5/*.json` — Tối thiểu **3–5 puzzle $5\times5$** (từ cơ bản đến nâng cao để stress test).
- `data/puzzles/extensions/*.json` — Bộ câu đố kiểm thử chứa manh mối `PARITY` và `COMPARE_COUNT`.
- `tests/test_puzzle_schema.py` — Mở rộng kiểm thử cú pháp cho các puzzle mới.
- `src/experiments/benchmark.py` — Script tự động chạy benchmark toàn bộ dataset và vẽ đồ thị.
- Báo cáo LaTeX (trên Prism): `content/01_phan_cong.tex` — Soạn thảo Mục 1 (Kế hoạch & Phân công).
- Báo cáo LaTeX (trên Prism): `content/05_thuc_nghiem.tex` & `content/06_han_che.tex` — Soạn thảo Mục 5 (Thực nghiệm) và Mục 6 (Hạn chế).

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Mở rộng Bộ Dữ liệu Câu đố (Puzzles)

1. **Bộ câu đố $5\times5$ (Stress Test):**
   - Thiết kế tối thiểu 3–5 file JSON câu đố kích thước $5\times5$ (25 ô).
   - Đảm bảo tính nhất quán, nghiệm duy nhất, và giải được bằng No-guess loop.
2. **Bộ câu đố chứa Manh mối Mở rộng (Extensions):**
   - Tạo ít nhất 2–3 puzzle chứa manh mối `PARITY(region, parity)` và `COMPARE_COUNT(region_1, op, region_2)`.
   - Cập nhật định dạng quy ước trong `docs/puzzle_schema.md` để TV1 và TV4 nắm rõ.
3. **Cập nhật Schema Test:**
   - Đảm bảo `tests/test_puzzle_schema.py` quét toàn bộ các thư mục mới (`5x5/`, `extensions/`) và pass 100%.

#### B. Xây dựng Module Thực nghiệm Tự động (`src/experiments/benchmark.py`)

1. **Tự động quét và giải hàng loạt:**
   - Quét qua toàn bộ các file `.json` trong `data/puzzles/` ($3\times3, 4\times4, 5\times5$).
   - Nạp vào `GameEngine` và cho `LogicAgent` tự động giải từ đầu đến cuối (`solve_all`).
2. **Thu thập đủ 6 thông số bắt buộc theo yêu cầu đồ án:**
   - Số biến chính ($N^2$) và số biến phụ trợ ($Aux$).
   - Số lượng mệnh đề CNF sinh ra ($KB_t$).
   - Số lượt gọi bộ giải SAT (`SAT calls`).
   - Tổng số quyết định (`decisions`), lan truyền (`propagations`), quay lui (`backtracks`).
   - Số bước suy luận (deduction steps / reveal waves).
   - Tổng thời gian thực thi (`runtime_ms` hoặc giây).
3. **Xuất báo cáo số liệu & Biểu đồ:**
   - Xuất bảng tổng hợp kết quả ra file CSV (`benchmark_results.csv`) và bảng Markdown cho báo cáo.
   - Sử dụng thư viện `matplotlib` vẽ các biểu đồ phân tích tự động:
     - Biểu đồ thời gian thực thi trung bình theo kích thước lưới ($3\times3, 4\times4, 5\times5$).
     - Biểu đồ tương quan giữa số lần lan truyền (propagations) và quay lui (backtracks).
   - Lưu các hình ảnh đồ thị sinh ra vào thư mục `img/` trên trang Prism.

#### C. Khởi động Soạn thảo Báo cáo LaTeX

- **Mục 1 (Kế hoạch & Phân công):** Bảng tổng hợp thành viên, MSSV, nhiệm vụ, Git branch, tỷ lệ phần trăm hoàn thành theo mẫu.
- **Mục 5 (Thực nghiệm):** Dựng khung phân tích, chuẩn bị sẵn các bảng số liệu rỗng để nạp kết quả từ benchmark.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình?:**
  - **TV3 (Phạm Anh Tuấn):** TV5 cần `LogicAgent` của TV3 để chạy benchmark tự động.
  - **TV1 (Dương Phan Minh Trí):** TV5 cần `CNFEncoder` hỗ trợ 2 Extensions để giải các puzzle extensions.
  - _(Trong lúc chờ, TV5 có thể tập trung tạo dataset $5\times5$ và viết khung benchmark trước)_.
- ⚠️ **Mình có đang block ai không?:**
  - Cung cấp schema 2 extensions cho TV1, TV4.
  - Cung cấp dataset $5\times5$ cho cả nhóm test ứng suất.
- 🛡️ **Quy tắc cô lập vùng code:**
  - TV5 làm việc trong `data/puzzles/`, `tests/test_puzzle_schema.py`, `src/experiments/` và LaTeX Mục 1, Mục 5.

---

### 4. Checklist hoàn thành Phase 2

- [ ] Cập nhật schema đặc tả cho 2 manh mối mở rộng `PARITY` và `COMPARE_COUNT` trong `docs/puzzle_schema.md`.
- [ ] Thiết kế và bổ sung tối thiểu 3–5 puzzle $5\times5$ trong `data/puzzles/5x5/`.
- [ ] Thiết kế và bổ sung các puzzle chứa Extensions trong `data/puzzles/extensions/`.
- [ ] Cập nhật `tests/test_puzzle_schema.py` pass 100% trên toàn bộ dataset mới.
- [ ] Cài đặt module `src/experiments/benchmark.py` thu thập đủ 6 chỉ số đo lường.
- [ ] Viết hàm tự động vẽ đồ thị `matplotlib` và xuất file ảnh cho báo cáo.
- [ ] Soạn thảo xong Mục 1 (`01_phan_cong.tex`) và khung Mục 5 (`05_thuc_nghiem.tex`) trên trang Prism.

> 💡 **Nhắc nhở:** Sau khi hoàn thành toàn bộ checklist trên, tiến hành tạo Pull Request từ `feature/qa-experiments` vào `develop` để chốt Code Freeze trước **23:59 Thứ Bảy, 21/11/2026**.

---

## Phase 1: Chuẩn hóa JSON Puzzle Schema & Xây dựng Bộ Puzzle 3x3, 4x4

- **Deadline:** **Thứ Bảy, 14/11/2026 — 23:59** _(Chốt tiến độ T7 hàng tuần)_
- **Mục tiêu Phase 1:** Phối hợp cùng TV1 & TV3 chốt cấu trúc file JSON câu đố trong 2 ngày đầu, tạo bộ dữ liệu puzzle $3\times3$ (tối thiểu 5 bài) và $4\times4$ (tối thiểu 5 bài) giải được hoàn toàn bằng suy luận logic không đoán mò, có nghiệm duy nhất, và viết unit test kiểm tra tính hợp lệ cú pháp trong `tests/test_puzzle_schema.py`.

### 1. Các file liên quan trong Phase 1

- `requirements.txt` — Cập nhật danh sách thư viện Python cho nhóm (nếu có bổ sung từ TV4).
- `data/puzzles/3x3/*.json` — Tối thiểu **5 puzzle $3\times3$** (từ dễ đến khó, đa dạng loại vùng & manh mối).
- `data/puzzles/4x4/*.json` — Tối thiểu **5 puzzle $4\times4$**.
- `tests/test_puzzle_schema.py` — Script/pytest tự động duyệt toàn bộ `.json` trong `data/puzzles/` và kiểm tra hợp lệ cú pháp.

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Định dạng JSON Puzzle Chuẩn hóa (Cần chốt với TV1 & TV3 ở Ngày 1–2)

Cấu trúc JSON gợi ý cho mỗi màn chơi:

```json
{
  "puzzle_id": "puzzle_3x3_01",
  "size": 3,
  "cells": [
    {
      "coord": "A1",
      "name": "Alice",
      "role": "Doctor",
      "secret_role": "CRIMINAL",
      "is_revealed_initially": true,
      "clue": {
        "id": "clue_A1",
        "type": "EXACTLY",
        "params": {
          "count": 1,
          "region_type": "ROW",
          "region_value": 1
        },
        "description": "Row 1 has exactly 1 Criminal."
      }
    }
  ]
}
```

- **Kiểm tra quy ước `params` cho đủ 6 mẫu cốt lõi:**
  - `FACT`: `{"target": "B2", "status": "INNOCENT"}`
  - `SAME` / `DIFFERENT`: `{"targets": ["A1", "C3"]}`
  - `EXACTLY` / `AT_LEAST` / `AT_MOST`:
    - `region_type = "ROW"` $\to$ `"region_value": 1..N`
    - `region_type = "COL"` $\to$ `"region_value": "A".."Z"`
    - `region_type = "NEIGHBORS"` $\to$ `"region_value": "B2"` (tọa độ ô tâm)
    - `region_type = "EXPLICIT"` $\to$ `"region_value": ["A1", "B2", "C3"]`
    - _(Chú ý: Nếu từ khóa `NO`, có thể biểu diễn bằng `EXACTLY` với `"count": 0`)_.

#### B. Thiết kế Bộ câu đố Kiểm thử ($3\times3$ và $4\times4$)

- **Quy tắc quan trọng:** Một câu đố chuẩn tắc của Griductive phải:
  1. **Nhất quán:** Lời giải `secret_role` trên toàn bộ các ô phải thỏa mãn 100% tất cả các manh mối.
  2. **Nghiệm duy nhất:** Không có 2 phép gán khác nhau cùng thỏa mãn toàn bộ manh mối.
  3. **Giải được không cần đoán (No-guess):** Từ các thẻ mở ban đầu ($KB_0$), người chơi/Agent có thể lần lượt suy diễn ra từng người một cho đến hết bàn cờ mà không bị kẹt ở giữa chừng.
- **Độ phủ các loại manh mối:** Bộ 10 puzzle (5 bài $3\times3$ + 5 bài $4\times4$) cần bao phủ đều tất cả 6 mẫu manh mối cốt lõi (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`) và tất cả 4 loại vùng (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`).
- **Tạo thêm ít nhất 1–2 file test biên (có thể để trong `tests/` hoặc đánh dấu riêng):** 1 puzzle bị thiếu manh mối (đa nghiệm / `AMBIGUOUS`) và 1 puzzle mâu thuẫn (`INCONSISTENT`) để test khả năng bắt lỗi của hệ thống ở Phase 2.

#### C. Script Kiểm tra Schema (`tests/test_puzzle_schema.py`)

Viết các test case dùng `pytest` tự động quét mọi file trong `data/puzzles/`:

- Kiểm tra đủ $N^2$ ô tương ứng với `"size": N`.
- Kiểm tra tên nhân vật sắp xếp/độc nhất, `secret_role` chỉ thuộc `{"CRIMINAL", "INNOCENT"}`.
- Kiểm tra `params` của từng `clue["type"]` hợp lệ, tọa độ tham chiếu không vượt ngoài bàn cờ, giá trị đếm $0 \le k \le |R|$.
- Kiểm tra ít nhất 1 thẻ có `is_revealed_initially == True` làm $KB_0$.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⚠️ **MÌNH LÀ BLOCKER LỚN NHẤT CỦA CẢ NHÓM TRONG 2 NGÀY ĐẦU! (RẤT QUAN TRỌNG):**
  - **TV1 (Dương Phan Minh Trí):** Cần cấu trúc `clue["type"]` và `clue["params"]` để code `CNFEncoder`.
  - **TV3 (Phạm Anh Tuấn):** Cần JSON Schema để code `Board.from_json()`.
  - **TV4 (Võ Nguyễn Việt Hoàng):** Cần ít nhất 1 file puzzle mẫu để hiển thị thử lên GUI.
  - 👉 **HẠN CHÓT BẮT BUỘC:** TV5 phải thảo luận và chốt cấu trúc JSON Schema gửi lên nhóm trước **23:59 Thứ Hai, 09/11/2026**! Nếu TV5 trễ mốc này, 3 bạn TV1, TV3, TV4 sẽ bị "chôn chân" hoặc tự chế format gây xung đột dữ liệu.
- ⏳ **Ai đang block mình?:**
  - Trong Phase 1, TV5 **không bị ai block**. TV5 có thể tham khảo luật chơi trong `docs/context/DESCRIPTION.md` để tự tay soạn thảo cấu trúc JSON ngay.
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV5 **chỉ làm việc** trong `data/puzzles/`, file `requirements.txt` và `tests/test_puzzle_schema.py`.
  - Không chỉnh sửa code logic trong `src/logic/`, `src/solver/` hay `src/engine/`.

---

### 4. Checklist hoàn thành Phase 1

- [x] **MỐC KHẨN CẤP:** Chốt xong chuẩn JSON Schema và tạo 1 file puzzle $3\times3$ mẫu gửi cả nhóm (Hạn chót: **Thứ Ba, 09/11**).
- [x] Tạo xong tối thiểu **5 puzzle $3\times3$** đạt chuẩn giải tay không đoán (lưu tại `data/puzzles/3x3/`).
- [x] Tạo xong tối thiểu **5 puzzle $4\times4$** đạt chuẩn giải tay không đoán (lưu tại `data/puzzles/4x4/`).
- [x] Đảm bảo tất cả các puzzle đều có đáp án đúng với mọi manh mối (verify bằng tay trong Phase 1, sẽ verify tự động bằng Uniqueness Check trong Phase 2).
- [x] Hoàn thiện `tests/test_puzzle_schema.py` kiểm tra toàn bộ cú pháp, tham số, tọa độ và chạy `pytest` pass 100%.
- [x] Kiểm tra và duy trì `requirements.txt` sạch sẽ, cài đặt được trên môi trường ảo mới.

> 💡 **Ghi chú:** Đã hoàn tất merge PR #1 vào `develop`.
