# Bộ puzzle 5×5 — Phase 2

Ba puzzle chuẩn dùng 6 loại manh mối cốt lõi, theo [schema dùng chung](../../../docs/context/puzzle_schema.md). Mỗi file có 25 ô theo row-major, tên nhân vật sắp theo bảng chữ cái, đủ hai thân phận, đủ 6 loại manh mối và 4 loại vùng. Mỗi vùng được dùng trong bộ này có tối đa 8 ô.

| Puzzle | Mức thiết kế | Ô mở ban đầu | Số bước mở thêm | Đặc điểm |
| --- | --- | --- | --- | --- |
| [puzzle_5x5_01.json](puzzle_5x5_01.json) | Cơ bản | A1, B1, C1 | 22 | Chuỗi FACT/SAME/DIFFERENT kết hợp đếm số lượng, lan truyền đơn vị đủ để chứng minh các bước |
| [puzzle_5x5_02.json](puzzle_5x5_02.json) | Trung bình | A1, B1 | 23 | Phối hợp hàng, cột và láng giềng, có vùng láng giềng đủ 8 ô |
| [puzzle_5x5_03.json](puzzle_5x5_03.json) | Nâng cao | A1, B1 | 23 | Phối hợp SAME và ràng buộc số lượng trên nhiều ô chưa biết, cần suy luận qua nhiều manh mối |

Mức thiết kế dùng để phân biệt ba bài trong bộ này. Với DPLL hiện tại, khi mỗi bước kiểm tra KB nhất quán rồi tìm phán đoán đầu tiên theo row-major, tổng decisions lần lượt là **0, 18, 49** và backtracks là **0, 0, 16**. Các số này chỉ tính vòng lặp mở thẻ, không tính kiểm tra nghiệm duy nhất; có thể thay đổi khi TV2 tối ưu solver. Benchmark chính thức sẽ được bổ sung trong task thực nghiệm.

Ví dụ bước đầu của bài nâng cao: clue A1 cho biết C1 và D1 cùng thân phận; clue B1 cho biết trong C1, D1 có ít nhất một Criminal. Kết hợp hai manh mối buộc cả C1 và D1 là Criminal. Không dùng đáp án bí mật để chọn phán đoán.

## Kiểm chứng dữ liệu

Chạy từ thư mục gốc với môi trường đã cài `requirements.txt`:

```bash
python -m pytest tests/test_puzzle_schema.py -q
```

Bộ test kiểm tra:

- Cấu trúc JSON, tọa độ và tính đúng của mọi manh mối với đáp án bí mật.
- Độ phủ 6 loại manh mối và 4 loại vùng trong từng puzzle.
- Toàn bộ manh mối tự xác định một nghiệm duy nhất: tìm model đầu bằng DPLL, chặn phép gán các biến chính rồi xác nhận UNSAT. Không thêm unit clauses từ đáp án bí mật hay ô mở ban đầu vào phép kiểm tra này.
- Giải hết bằng no-guess loop: ở mỗi bước chỉ mã hóa manh mối đã mở và thân phận công khai, xác nhận KB là SAT rồi chứng minh phán đoán bằng truy vấn đối lập UNSAT. Chỉ sau đó mới gọi GameEngine để mở thẻ.

Vòng lặp trong test là công cụ kiểm định dataset của TV5. LogicAgent và benchmark ứng dụng vẫn thuộc các task Phase 2 tiếp theo.
