# Bộ puzzle extensions — Phase 2

Ba puzzle theo [schema dùng chung](../../../docs/context/puzzle_schema.md), có core clues kết hợp `PARITY` và/hoặc `COMPARE_COUNT`. Mỗi vùng extension có tối đa 8 ô. Các file đầy đủ được sắp theo row-major, tên nhân vật theo bảng chữ cái.

| Puzzle | Kích thước | Extensions | Ô mở ban đầu | Số bước mở thêm |
| --- | --- | --- | --- | --- |
| [puzzle_ext_parity_3x3_01.json](puzzle_ext_parity_3x3_01.json) | 3×3 | `PARITY` | A1 | 8 |
| [puzzle_ext_compare_3x3_01.json](puzzle_ext_compare_3x3_01.json) | 3×3 | `COMPARE_COUNT` | A1 | 8 |
| [puzzle_ext_mixed_4x4_01.json](puzzle_ext_mixed_4x4_01.json) | 4×4 | Cả hai | A1, B1 | 14 |

## Độ phủ và suy luận mẫu

- Bộ parity bao phủ `EVEN`, `ODD` và đủ 4 loại vùng: hàng, cột, láng giềng, liệt kê trực tiếp. Bài kết hợp có hai vùng parity đủ 8 ô (clue A3 và D4).
- Bộ so sánh bao phủ `<`, `>`, `=` và các vùng giao nhau. Ví dụ clue B1 của bài so sánh đặt số Criminal trong `{C1, B1}` bằng `{A1, B1}`. Cùng một ô B1 được tính ở cả hai vế, nên C1 và A1 phải cùng thân phận.
- Clue D3 của bài kết hợp so sánh `{A4, B4, C4}` với `{A4}` bằng dấu `=`; A4 là phần giao, nên B4 và C4 đều là Innocent.
- Extensions có vai trò cần thiết: bỏ tất cả extensions thì mỗi bài có nhiều nghiệm và không chứng minh được bước mở thẻ đầu tiên từ trạng thái ban đầu.

Vết mở thẻ theo row-major:

- Bài parity và bài so sánh: `B1 → C1 → A2 → B2 → C2 → A3 → B3 → C3`.
- Bài kết hợp: `C1 → D1 → A2 → B2 → C2 → D2 → A3 → A4 → B3 → C3 → D3 → B4 → C4 → D4`.

## Kiểm chứng dữ liệu

Chạy từ thư mục gốc với môi trường đã cài `requirements.txt`:

```bash
python -m pytest tests/test_puzzle_schema.py -q
```

Bộ kiểm định của TV5 xác nhận:

- Cấu trúc JSON, tham số, tọa độ, giới hạn riêng từng vùng và đáp án thỏa mọi manh mối.
- Toàn bộ manh mối tự xác định đúng một nghiệm, không thêm các thân phận bí mật làm ràng buộc.
- No-guess loop chỉ sử dụng manh mối của ô đã mở và thân phận công khai. Mỗi bước chọn ô đầu tiên có cùng thân phận trong mọi phép gán còn có thể; chỉ sau khi chứng minh mới đối chiếu đáp án và mở manh mối mới.
- Các biên 0/1/8/9 ô, vùng trùng tọa độ, vùng rỗng, hai vùng giống nhau, vùng giao nhau và hai vùng 8 ô không giao nhau có hợp 16 ô.

Kiểm chứng nghiệm và no-guess ở đây dùng đánh giá ngữ nghĩa trực tiếp, vét cạn 512 phép gán cho 3×3 và 65.536 phép gán cho 4×4. Oracle chỉ nằm trong test, không gọi CNFEncoder, DPLLSolver hoặc mock inference của GUI để giải extensions. Không dùng vét cạn này cho dataset 5×5.

Engine, encoder và GUI thật hiện chưa hỗ trợ hai loại manh mối mới. Nghiệm thu tích hợp và benchmark qua LogicAgent cần thực hiện sau khi TV1/TV3/TV4 hoàn thành phần hỗ trợ extensions; kết quả kiểm định dataset không thay thế các kiểm tra đó.
