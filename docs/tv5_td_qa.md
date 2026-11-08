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
  - Trong Phase 1, TV5 **không bị ai block**. TV5 có thể tham khảo luật chơi trong `0_docs/DESCRIPTION.md` để tự tay soạn thảo cấu trúc JSON ngay.
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV5 **chỉ làm việc** trong `data/puzzles/`, file `requirements.txt` và `tests/test_puzzle_schema.py`.
  - Không chỉnh sửa code logic trong `src/logic/`, `src/solver/` hay `src/engine/`.

---

### 4. Checklist hoàn thành Phase 1

- [ ] **MỐC KHẨN CẤP:** Chốt xong chuẩn JSON Schema và tạo 1 file puzzle $3\times3$ mẫu gửi cả nhóm (Hạn chót: **Thứ Ba, 09/11**).
- [ ] Tạo xong tối thiểu **5 puzzle $3\times3$** đạt chuẩn giải tay không đoán (lưu tại `data/puzzles/3x3/`).
- [ ] Tạo xong tối thiểu **5 puzzle $4\times4$** đạt chuẩn giải tay không đoán (lưu tại `data/puzzles/4x4/`).
- [ ] Đảm bảo tất cả các puzzle đều có đáp án đúng với mọi manh mối (verify bằng tay trong Phase 1, sẽ verify tự động bằng Uniqueness Check trong Phase 2).
- [ ] Hoàn thiện `tests/test_puzzle_schema.py` kiểm tra toàn bộ cú pháp, tham số, tọa độ và chạy `pytest` pass 100%.
- [ ] Kiểm tra và duy trì `requirements.txt` sạch sẽ, cài đặt được trên môi trường ảo mới.
- [ ] Tạo Pull Request từ `feature/qa-experiments` vào `develop` trước **23:59 Thứ Bảy, 14/11/2026**.
