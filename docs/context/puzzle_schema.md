# ĐẶC TẢ ĐỊNH DẠNG DỮ LIỆU CÂU ĐỐ (JSON PUZZLE SCHEMA)

> **Tài liệu dùng chung cho cả nhóm (TV1, TV3, TV4, TV5)**  
> **Người biên soạn:** TV5 — Lê Tấn Dũng (24120290)  
> **Cập nhật:** 16/11/2026 — Bổ sung quy ước extensions cho Phase 2

Tài liệu này chuẩn hóa cấu trúc dữ liệu của các file câu đố (`.json`) trong thư mục `data/puzzles/`, làm cơ sở để:
- **TV1 (`CNFEncoder`):** Biết chính xác cấu trúc `clue["type"]` và `clue["params"]` để sinh mệnh đề CNF.
- **TV3 (`Board` & `GameEngine`):** Parse file bằng `Board.from_json()` và tính toán các vùng (`get_region_cells`).
- **TV4 (`GUI`):** Đọc các thuộc tính để hiển thị lên lưới giao diện và bảng manh mối.

Đây là tài liệu schema dùng chung tại `docs/context/puzzle_schema.md`. Phase 2 giữ nguyên định dạng 6 manh mối cốt lõi, bổ sung 3 extensions `PARITY`, `COMPARE_COUNT` và `COMPOUND` ở mục 6. Đặc tả extensions là hợp đồng dữ liệu để TV1, TV3, TV4 và TV5 triển khai.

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
7. `face` (*chuỗi, tùy chọn*): ID ảnh chân dung trong manifest của GUI. Đây là metadata hiển thị công khai, kể cả khi thẻ còn úp. Khi thiếu ID hoặc ID rỗng/không phải chuỗi, GUI dùng ID theo vị trí ô. Nếu kho ảnh không có ID được chọn, GUI hiển thị chữ cái đầu tên nhân vật.

File JSON được đọc dưới dạng UTF-8, có thể kèm BOM.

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
- `type` (*chuỗi*): Một trong 6 loại manh mối cốt lõi (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`) hoặc 3 extensions (`PARITY`, `COMPARE_COUNT`, `COMPOUND`).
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

Quy tắc chung cho các vùng:

- Tọa độ và tên loại vùng dùng chữ in hoa đúng chuẩn; mọi ô tham chiếu phải nằm trong bàn cờ. Trong JSON, hàng phải là số nguyên, không nhận chuỗi số hoặc boolean.
- Một vùng là một tập ô: `EXPLICIT` không được chứa tọa độ lặp. Thứ tự liệt kê không thay đổi ngữ nghĩa; khi duyệt suy luận, dùng thứ tự row-major.
- `NEIGHBORS` phải có `region_value` là tọa độ tâm, không ngầm lấy ô sở hữu manh mối làm tâm.
- Ô sở hữu manh mối chỉ được tính khi chính nó thuộc vùng. Ví dụ, `NEIGHBORS` loại ô tâm, còn `ROW` có thể bao gồm ô sở hữu.
- Vùng của 3 manh mối đếm cốt lõi phải không rỗng. Riêng extensions cho phép `EXPLICIT` rỗng theo quy tắc tại mục 6.

---

## 6. Đặc tả 3 Manh mối Mở rộng (Extensions)

Các ví dụ sau là đối tượng `clue` hoàn chỉnh, đặt trong trường `clue` của một ô. Các trường `id`, `type`, `params`, `description` giữ nguyên ý nghĩa ở mục 3. `description` chỉ phục vụ hiển thị; logic phải được tính từ `type` và `params`.

**Giới hạn bắt buộc của Extensions:** Mỗi vùng của extensions (bao gồm cả các vùng con bên trong `COMPOUND`) chứa tối đa **8 ô** sau khi resolve theo mục 5, để hỗ trợ mã hóa CNF trực tiếp.

- `PARITY`: $0 \le |R| \le 8$.
- `COMPARE_COUNT`: $0 \le |R_1| \le 8$ và $0 \le |R_2| \le 8$, kiểm tra riêng từng vùng. Hợp hai vùng có thể chứa tối đa 16 ô; không áp giới hạn 8 lên hợp.
- `COMPOUND`: mỗi vùng con bên trong các manh mối con có tối đa **8 ô**; giới hạn độ sâu lồng nhau tối đa 2 cấp (`COMPOUND` cấp ngoài là cấp 1, `COMPOUND` lồng bên trong là cấp 2; không cho phép lồng cấp 3).
- Áp dụng cho mọi loại vùng (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`), tính cả các ô đã mở và chưa mở. Không tính kích thước vùng theo số ô còn chưa biết.
- Vùng có từ 9 ô trở lên là lỗi dữ liệu: bộ nạp/validator và encoder phải từ chối bằng `ValueError` rõ ràng trước khi mã hóa, nêu tên vùng và kích thước vượt giới hạn. Không cắt bớt ô hoặc trả `UNSAT` thay cho lỗi dữ liệu.
- `EXPLICIT` có tọa độ trùng vẫn bị từ chối theo mục 5, không tự loại trùng để lọt giới hạn. Vùng rỗng chỉ được biểu diễn bằng `EXPLICIT` và có ngữ nghĩa như bên dưới.
- Giới hạn này dành riêng cho các extensions, không thay đổi kích thước bàn cờ 3×3/4×4/5×5 hoặc quy tắc của 6 manh mối cốt lõi.

### 6.1 `PARITY` (Số tội phạm chẵn hoặc lẻ trong một vùng)

Gọi $R$ là tập ô của vùng, $s(R) = \sum_{i \in R} C_i$. Manh mối yêu cầu:

- `EVEN`: $s(R) \bmod 2 = 0$.
- `ODD`: $s(R) \bmod 2 = 1$.

```json
{
  "id": "clue_A1",
  "type": "PARITY",
  "params": {
    "region_type": "ROW",
    "region_value": 1,
    "parity": "EVEN"
  },
  "description": "Hàng 1 có số tội phạm chẵn."
}
```

| Trường bắt buộc trong `params` | Giá trị hợp lệ |
| --- | --- |
| `region_type` | `ROW`, `COL`, `NEIGHBORS`, `EXPLICIT` |
| `region_value` | Giá trị tương ứng theo mục 5; vùng sau khi resolve có tối đa 8 ô |
| `parity` | Chuỗi `EVEN` hoặc `ODD` |

Quy tắc kiểm tra và trường hợp biên:

- Cả 3 trường trên đều bắt buộc; `parity` không nhận số, boolean, chữ thường hoặc giá trị khác.
- Kiểm tra $|R| \le 8$ trước khi mã hóa hoặc đánh giá; vùng 9 ô trở lên bị từ chối kể cả khi các ô đã biết hết thân phận.
- Đếm số Criminal trong vùng, không đếm số ô hoặc số Innocent. Số 0 là chẵn.
- Vùng một ô: `EVEN` buộc ô đó là Innocent; `ODD` buộc ô đó là Criminal.
- Cho phép `{"region_type": "EXPLICIT", "region_value": []}`: `EVEN` luôn đúng, `ODD` luôn sai. Đây là dữ liệu hợp lệ về cấu trúc; trường hợp luôn sai làm KB mâu thuẫn.
- Không dùng `count` hay `k` thay cho `parity`.

**Highlight cho TV4:** Làm nổi bật toàn bộ vùng $R$ bằng một màu, như manh mối đếm thông thường. Chỉ hiển thị manh mối sau khi ô sở hữu đã mở.

### 6.2 `COMPARE_COUNT` (So sánh số tội phạm giữa hai vùng)

Manh mối yêu cầu $s(R_1)\ \text{op}\ s(R_2)$, trong đó `op` là một trong 3 chuỗi `<`, `>`, `=`. Thứ tự hai vùng xác định vế trái và vế phải; không được hoán đổi mà giữ nguyên phép so sánh.

```json
{
  "id": "clue_B1",
  "type": "COMPARE_COUNT",
  "params": {
    "region_1": {
      "region_type": "ROW",
      "region_value": 1
    },
    "op": ">",
    "region_2": {
      "region_type": "COL",
      "region_value": "B"
    }
  },
  "description": "Hàng 1 có nhiều tội phạm hơn cột B."
}
```

| Trường bắt buộc trong `params` | Giá trị hợp lệ |
| --- | --- |
| `region_1` | Đối tượng gồm `region_type` và `region_value` theo mục 5; vế trái, tối đa 8 ô |
| `op` | Chuỗi `<`, `>`, `=`; không dùng `==`, `<=`, `>=`, `!=` |
| `region_2` | Đối tượng gồm `region_type` và `region_value` theo mục 5; vế phải, tối đa 8 ô |

Quy tắc kiểm tra và trường hợp biên:

- Cả 3 trường trên đều bắt buộc; hai vùng phải là các đối tượng độc lập, không phải danh sách tọa độ trực tiếp. Vùng liệt kê dùng `region_type: "EXPLICIT"` bên trong từng đối tượng.
- Kiểm tra riêng kích thước hai vùng: 8 ô so với 8 ô hợp lệ, 9 ô so với 3 ô bị từ chối. Hai vùng 8 ô không giao nhau vẫn hợp lệ dù hợp của chúng có 16 ô.
- Không dùng các tên thay thế như `region1`, `left`, `right` hoặc `operator` trong dữ liệu chuẩn.
- Hai vùng được phép giao nhau hoặc giống hệt nhau. Mỗi ô được đếm một lần trong mỗi vùng mà nó thuộc về, dùng cùng một biến $C_i$ cho cả hai vế; không tạo biến thân phận độc lập cho phần giao.
- Ví dụ trên bàn 3×3: $R_1 = \{A1,B1,C1\}$ và $R_2 = \{B1,B2,B3\}$ giao tại `B1`. Nếu chỉ `B1` và `A1` là Criminal thì hai số đếm là 2 và 1, nên `>` đúng, `<` và `=` sai.
- Cho phép vùng `EXPLICIT` rỗng; số đếm của vùng rỗng là 0. Hai vùng giống nhau (kể cả cùng rỗng) khiến `=` luôn đúng, còn `<` và `>` luôn sai. Không coi các trường hợp này là lỗi cấu trúc.

**Highlight cho TV4:** Giữ riêng hai tập ô $R_1$ và $R_2$ để biểu diễn bằng hai màu và gắn nhãn rõ vế trái/vế phải. Ô thuộc $R_1 \cap R_2$ phải có dấu hiệu thuộc cả hai vùng (ví dụ hai viền hoặc ký hiệu kết hợp), không bị màu của vùng sau ghi đè mất ý nghĩa. Danh sách ô liên quan chung là hợp $R_1 \cup R_2$, loại trùng và sắp theo row-major; danh sách hợp không thay thế hai vùng khi tính số đếm.

### 6.3 `COMPOUND` (Manh mối phức hợp)

Manh mối kết hợp các manh mối con $\Phi_1, \dots, \Phi_k$ bằng một phép toán logic mệnh đề (`op`):

- `AND`: $\Phi_1 \land \dots \land \Phi_k$ ($2 \le k \le 4$)
- `OR`: $\Phi_1 \lor \dots \lor \Phi_k$ ($2 \le k \le 4$)
- `IMPLIES`: $\Phi_1 \rightarrow \Phi_2$ ($k = 2$, giữ nguyên thứ tự vế điều kiện $\to$ vế kết luận)
- `XOR`: $\Phi_1 \oplus \Phi_2$ ($k = 2$)
- `IFF`: $\Phi_1 \leftrightarrow \Phi_2$ ($k = 2$)
- `NOT`: $\neg \Phi_1$ ($k = 1$)

```json
{
  "id": "clue_A1",
  "type": "COMPOUND",
  "params": {
    "op": "IMPLIES",
    "clues": [
      {
        "type": "FACT",
        "params": { "target": "B1", "status": "CRIMINAL" }
      },
      {
        "type": "EXACTLY",
        "params": { "count": 2, "region_type": "ROW", "region_value": 2 }
      }
    ]
  },
  "description": "Nếu B1 là Tội phạm thì hàng 2 có đúng 2 Tội phạm."
}
```

| Trường bắt buộc trong `params` | Giá trị hợp lệ |
| --- | --- |
| `op` | Chuỗi in hoa: `"AND"`, `"OR"`, `"XOR"`, `"IMPLIES"`, `"IFF"`, hoặc `"NOT"` |
| `clues` | Mảng các đối tượng manh mối con (`type`, `params`); `NOT` đúng 1 phần tử; `IMPLIES`/`XOR`/`IFF` đúng 2 phần tử; `AND`/`OR` từ 2 đến 4 phần tử |

Quy tắc kiểm tra và trường hợp biên:

- Không dùng các tên trường thay thế (`operator`, `connective`, `sub_clues`, `subclues`, `left`, `right`, `operands`, `clauses`) hoặc chuỗi `op` chữ thường.
- Các manh mối con chỉ bắt buộc `type` và `params` (không bắt buộc `id` và `description`; nếu có phải là chuỗi không rỗng).
- Cho phép manh mối con là 6 core clues, `PARITY`, `COMPARE_COUNT`, hoặc `COMPOUND` lồng nhau với **độ sâu tối đa 2 cấp** (không cho phép lồng cấp 3).
- Mọi vùng bên trong các manh mối con phải có tối đa 8 ô. Manh mối đếm cốt lõi (`EXACTLY`, `AT_LEAST`, `AT_MOST`) bên trong `COMPOUND` vẫn không cho phép vùng rỗng; riêng `PARITY` và `COMPARE_COUNT` bên trong `COMPOUND` vẫn cho phép `EXPLICIT` rỗng.

**Highlight cho TV4:** Giữ danh sách các nhóm ô của từng manh mối con trong `ClueView.regions` và hợp tất cả các ô liên quan theo thứ tự row-major (loại trùng) trong `ClueView.region` để highlight toàn bộ các ô liên quan trên bàn cờ.

### 6.4 Quy ước tích hợp và kiểm chứng

- **TV1:** Đọc các trường chuẩn trên để mã hóa CNF (`PARITY` qua Tseitin XOR, `COMPARE_COUNT` qua mạng ngưỡng đơn phân, `COMPOUND` qua **Tseitin Reification**) và đánh giá ngữ nghĩa trực tiếp; kiểm tra giới hạn 8 ô cho từng vùng ở cả hai đường xử lý. Kiểm chứng chéo trường hợp vùng rỗng, vùng một ô, vùng giao nhau, hai vùng giống nhau, cả 6 toán tử `COMPOUND` và lồng cấp 2.
- **TV3:** Kiểm tra cấu trúc, độ sâu lồng nhau và giới hạn 8 ô cho từng vùng khi nạp puzzle; với `PARITY`, resolve vùng từ `clue["params"]`; với `COMPARE_COUNT`, resolve riêng `params["region_1"]` và `params["region_2"]`; với `COMPOUND`, đệ quy kiểm tra toàn bộ cây `clues`. Agent chỉ nhận các manh mối đã mở và trạng thái đã biết.
- **TV4:** Dùng các vùng đã resolve để highlight; bộ đọc JSON/adapter thật giữ đủ cấu trúc extensions (`ClueView.regions` + `ClueView.region`).
- **TV5:** Mở rộng kiểm thử schema và ngữ nghĩa theo đặc tả này trước khi đưa puzzle extensions vào bộ benchmark chính thức. Puzzle chuẩn phải có đáp án bí mật thỏa mọi manh mối, nghiệm duy nhất và giải được bằng no-guess loop; puzzle cố tình mâu thuẫn phải được đánh dấu riêng như edge cases.
- Module chưa hỗ trợ một loại extension phải báo lỗi rõ ràng, không bỏ qua manh mối rồi kết luận puzzle đã được giải hoặc có nghiệm duy nhất.

Các trường hợp kiểm thử bắt buộc cho giới hạn vùng và độ sâu (mọi tọa độ đều thuộc bàn cờ và không trùng trong cùng vùng):

| Trường hợp | Kết quả kiểm tra kích thước / cấu trúc |
| --- | --- |
| `PARITY` với vùng 0, 1 hoặc 8 ô | Chấp nhận cấu trúc; đánh giá ngữ nghĩa theo `parity` |
| `PARITY` với vùng 9 ô hoặc cả 25 ô của bàn 5×5 | Từ chối bằng `ValueError` |
| `COMPARE_COUNT` với hai vùng 8 ô không giao nhau trên bàn 4×4 | Chấp nhận cấu trúc; hợp 16 ô vẫn hợp lệ |
| `COMPARE_COUNT` với hai vùng 8 ô có giao nhau | Chấp nhận cấu trúc; phần giao dùng chung biến |
| `COMPARE_COUNT` với vùng trái 9 ô hoặc vùng phải 9 ô | Từ chối bằng `ValueError` bất kể kích thước vùng còn lại |
| `COMPOUND` lồng cấp 2 với mọi vùng con $\le 8$ ô | Chấp nhận cấu trúc; giữ nguyên ngữ nghĩa trên biến chính |
| `COMPOUND` lồng cấp 3 hoặc chứa vùng con 9 ô / sai số ngôi `op` | Từ chối bằng `ValueError` |

---

## 7. Ví dụ Cấu trúc Puzzle 3x3 (Rút gọn)

Ví dụ dưới chỉ minh họa hai ô đầu. File puzzle thực tế phải có đủ 9 ô theo row-major; đây không phải một puzzle hoàn chỉnh để nạp trực tiếp. Các file hoàn chỉnh hiện có tại `data/puzzles/3x3/` và `data/puzzles/4x4/`.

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
