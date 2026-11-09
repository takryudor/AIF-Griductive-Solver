# ĐẶC TẢ ĐỊNH DẠNG DỮ LIỆU CÂU ĐỐ (JSON PUZZLE SCHEMA)

> **Tài liệu dùng chung cho cả nhóm (TV1, TV3, TV4, TV5)**  
> **Người biên soạn:** TV5 — Lê Tấn Dũng (24120290)  
> **Cập nhật:** 09/11/2026

Tài liệu này chuẩn hóa cấu trúc dữ liệu của các file câu đố (`.json`) trong thư mục `data/puzzles/`, làm cơ sở để:
- **TV1 (`CNFEncoder`):** Biết chính xác cấu trúc `clue["type"]` và `clue["params"]` để sinh mệnh đề CNF.
- **TV3 (`Board` & `GameEngine`):** Parse file bằng `Board.from_json()` và tính toán các vùng (`get_region_cells`).
- **TV4 (`GUI`):** Đọc các thuộc tính để hiển thị lên lưới giao diện và bảng manh mối.

---

## 1. Cấu trúc Cấp cao (Root Object)

Mỗi file puzzle là một đối tượng JSON hợp lệ gồm 3 trường chính:

```json
{
  "puzzle_id": "puzzle_3x3_01",
  "size": 3,
  "cells": [ ... ]
}
```

- `puzzle_id` (*chuỗi*): Định danh duy nhất của câu đố (ví dụ: `"puzzle_3x3_01"`, `"puzzle_4x4_02"`).
- `size` (*số nguyên*): Kích thước cạnh bàn cờ $N$ ($N \in \{3, 4, 5\}$).
- `cells` (*mảng*): Danh sách gồm đúng $N^2$ đối tượng ô nhân vật, sắp xếp theo thứ tự *row-major* (hàng 1 từ trái qua phải, rồi đến hàng 2,...).

---

## 2. Cấu trúc Ô Nhân vật (Cell Object)

Mỗi phần tử trong mảng `cells` đại diện cho một ô trên bàn cờ:

```json
{
  "coord": "A1",
  "name": "Alice",
  "role": "Doctor",
  "secret_role": "CRIMINAL",
  "is_revealed_initially": true,
  "clue": { ... }
}
```

### Chi tiết các trường:
1. `coord` (*chuỗi*): Tọa độ chuẩn của ô trên lưới:
   - Cột: Chữ cái in hoa bắt đầu từ `"A"`, `"B"`, `"C"`,...
   - Hàng: Số nguyên từ $1, 2, \dots, N$.
   - Ví dụ: `"A1"`, `"B2"`, `"C3"`, `"D4"`.
2. `name` (*chuỗi*): Tên hiển thị của nhân vật (dùng cho GUI).
3. `role` (*chuỗi*): Nghề nghiệp của nhân vật (dùng cho GUI).
4. `secret_role` (*chuỗi*): Thân phận thực sự (đáp án bí mật của ô). Chỉ nhận một trong hai giá trị:
   - `"CRIMINAL"`: Tội phạm ($C_i = \text{True}$).
   - `"INNOCENT"`: Vô tội ($C_i = \text{False}$).
5. `is_revealed_initially` (*boolean*):
   - `true`: Thẻ bài được lật ngửa ngay từ đầu ván chơi, tạo thành cơ sở tri thức công khai ban đầu ($KB_0$).
   - `false`: Thẻ bài đang úp, người chơi/Agent phải dùng logic chứng minh mới được lật mở.
6. `clue` (*đối tượng*): Manh mối gắn liền với nhân vật này.

---

## 3. Cấu trúc Manh mối (Clue Object)

```json
{
  "id": "clue_A1",
  "type": "EXACTLY",
  "params": { ... },
  "description": "Row 1 has exactly 1 Criminal."
}
```

- `id` (*chuỗi*): Định danh manh mối (thường gắn với tọa độ, ví dụ `"clue_A1"`).
- `type` (*chuỗi*): Một trong 6 loại manh mối cốt lõi (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`).
- `params` (*đối tượng*): Tham số chi tiết phụ thuộc vào `type`.
- `description` (*chuỗi*): Lời mô tả bằng ngôn ngữ tự nhiên hiển thị trên giao diện người dùng.

---

## 4. Đặc tả Chi tiết 6 Loại Manh mối Cốt lõi (`params`)

### 4.1 `FACT` (Khẳng định thân phận một người)
- **Ý nghĩa:** Khẳng định nhân vật tại ô `target` mang thân phận xác định.
- **Cấu trúc `params`:**
  ```json
  {
    "target": "B2",
    "status": "INNOCENT"
  }
  ```
  *(Giá trị `status` chỉ có thể là `"CRIMINAL"` hoặc `"INNOCENT"`).*

### 4.2 `SAME` (Hai người cùng thân phận)
- **Ý nghĩa:** Hai nhân vật cùng là Criminal hoặc cùng là Innocent ($C_i \leftrightarrow C_j$).
- **Cấu trúc `params`:**
  ```json
  {
    "targets": ["A1", "C3"]
  }
  ```

### 4.3 `DIFFERENT` (Hai người khác thân phận)
- **Ý nghĩa:** Trong hai người, một người là Criminal và người kia là Innocent ($C_i \oplus C_j$).
- **Cấu trúc `params`:**
  ```json
  {
    "targets": ["A2", "B1"]
  }
  ```

### 4.4 `EXACTLY` (Đúng $k$ tội phạm trong một vùng)
- **Ý nghĩa:** Trong vùng chỉ định có chính xác $k$ người là Criminal.
- **Cấu trúc `params`:**
  ```json
  {
    "count": 1,
    "region_type": "ROW",
    "region_value": 1
  }
  ```
- *Lưu ý:* Manh mối dạng **`NO`** (ví dụ: *"Không có tội phạm nào ở cột B"*) được biểu diễn bằng `EXACTLY` với `"count": 0`.

### 4.5 `AT_LEAST` (Có ít nhất $k$ tội phạm trong một vùng)
- **Ý nghĩa:** Trong vùng chỉ định có $\ge k$ người là Criminal.
- **Cấu trúc `params`:**
  ```json
  {
    "count": 2,
    "region_type": "COL",
    "region_value": "B"
  }
  ```

### 4.6 `AT_MOST` (Có nhiều nhất $k$ tội phạm trong một vùng)
- **Ý nghĩa:** Trong vùng chỉ định có $\le k$ người là Criminal.
- **Cấu trúc `params`:**
  ```json
  {
    "count": 1,
    "region_type": "NEIGHBORS",
    "region_value": "B2"
  }
  ```

---

## 5. Quy cách Vùng tham chiếu (`region_type` & `region_value`)

Hệ thống hỗ trợ 4 loại vùng bắt buộc:

1. **`"ROW"` (Hàng):**
   - `region_value`: Số nguyên từ $1$ đến $N$ (ví dụ: `1`, `2`, `3`).
   - Ô thuộc vùng: Toàn bộ các ô có cùng số hàng (ví dụ hàng `1` $\implies$ `["A1", "B1", "C1"]`).
2. **`"COL"` (Cột):**
   - `region_value`: Chuỗi ký tự cột (ví dụ: `"A"`, `"B"`, `"C"`).
   - Ô thuộc vùng: Toàn bộ các ô có cùng chữ cái cột (ví dụ cột `"B"` $\implies$ `["B1", "B2", "B3"]`).
3. **`"NEIGHBORS"` (Láng giềng kề cận):**
   - `region_value`: Tọa độ ô trung tâm (ví dụ: `"B2"`).
   - Ô thuộc vùng: Các ô tiếp xúc ngang, dọc hoặc chéo xung quanh ô tâm (**không bao gồm chính ô tâm**).
   - *Số lượng ô:* Ô giữa = 8, ô cạnh = 5, ô góc = 3 láng giềng.
4. **`"EXPLICIT"` (Vùng liệt kê trực tiếp):**
   - `region_value`: Mảng danh sách tọa độ ô cụ thể (ví dụ: `["A1", "B2", "C3"]`).
   - Ô thuộc vùng: Đúng danh sách tọa độ được cung cấp.

---

## 6. Ví dụ Mẫu Hoàn chỉnh (File Puzzle 3x3)

```json
{
  "puzzle_id": "puzzle_3x3_01",
  "size": 3,
  "cells": [
    {
      "coord": "A1",
      "name": "Alice",
      "role": "Doctor",
      "secret_role": "INNOCENT",
      "is_revealed_initially": true,
      "clue": {
        "id": "clue_A1",
        "type": "EXACTLY",
        "params": {
          "count": 1,
          "region_type": "ROW",
          "region_value": 1
        },
        "description": "Hàng 1 có đúng 1 Tội phạm."
      }
    },
    {
      "coord": "B1",
      "name": "Bob",
      "role": "Lawyer",
      "secret_role": "CRIMINAL",
      "is_revealed_initially": false,
      "clue": {
        "id": "clue_B1",
        "type": "FACT",
        "params": {
          "target": "C1",
          "status": "INNOCENT"
        },
        "description": "C1 là Vô tội."
      }
    }
  ]
}
```
