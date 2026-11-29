# Bộ puzzle extensions — Phase 2

Mười puzzle theo [schema dùng chung](../../../docs/context/puzzle_schema.md), kết hợp 6 manh mối cốt lõi với `PARITY`, `COMPARE_COUNT` và `COMPOUND`. Mỗi vùng extension (kể cả bên trong `COMPOUND`) có tối đa 8 ô. Các file đầy đủ được sắp theo row-major, tên nhân vật theo bảng chữ cái.

Bảy bài nâng cao (`puzzle_ext_compound_3x3_01`, `puzzle_ext_compound_4x4_01`, `puzzle_ext_hard_4x4_01`, `puzzle_ext_mixed_5x5_01`, `puzzle_ext_hard_5x5_02`, `puzzle_ext_all_5x5_01`, `puzzle_ext_compound_hard_5x5_01`) được sinh bằng bộ sinh 5 pha thuần Python nâng cấp ([`src/experiments/puzzle_generator.py`](../../../src/experiments/puzzle_generator.py)) nhằm tạo các chuỗi suy luận sâu (`Deep >= 3`), cần ghép nhiều manh mối không cục bộ và ép bộ giải DPLL quay lui mạnh.

| Puzzle | Kích thước | Điểm / Mức (Seed) | Extensions | Ô mở ban đầu | Multi ≥ 2 | Non-UP | Default Dec/BT | DLIS Dec/BT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [puzzle_ext_parity_3x3_01.json](puzzle_ext_parity_3x3_01.json) | 3×3 | 46.9 · Medium (thủ công) | `PARITY` | A1 | 0/8 | 0/8 | 0 / 0 | 0 / 0 |
| [puzzle_ext_compare_3x3_01.json](puzzle_ext_compare_3x3_01.json) | 3×3 | 44.6 · Medium (thủ công) | `COMPARE_COUNT` | A1 | 0/8 | 0/8 | 0 / 0 | 0 / 0 |
| [puzzle_ext_compound_3x3_01.json](puzzle_ext_compound_3x3_01.json) | 3×3 | 83.2 · Expert (`3115`) | Cả 3 (COMPOUND chủ đạo) | A1, C3 | 5/7 | 4/7 | 123 / 67 | 113 / 40 |
| [puzzle_ext_mixed_4x4_01.json](puzzle_ext_mixed_4x4_01.json) | 4×4 | 56.5 · Medium (thủ công) | `PARITY`, `COMPARE_COUNT` | A1, B1 | 1/14 | 0/14 | 50 / 0 | 50 / 0 |
| [puzzle_ext_compound_4x4_01.json](puzzle_ext_compound_4x4_01.json) | 4×4 | 81.9 · Expert (`3515`) | Cả 9 dạng (gồm lồng cấp 2) | A2, D3 | 11/14 | 9/14 | 834 / 305 | 782 / 186 |
| [puzzle_ext_hard_4x4_01.json](puzzle_ext_hard_4x4_01.json) | 4×4 | 86.1 · Expert (`3022`) | `PARITY`, `COMPARE_COUNT` | A1, D4 | 11/14 | 10/14 | 757 / 525 | 636 / 228 |
| [puzzle_ext_mixed_5x5_01.json](puzzle_ext_mixed_5x5_01.json) | 5×5 | 77.2 · Expert (`5024`) | 6 core + 2 ext | B1, E4 | 16/23 | 7/23 | 1050 / 377 | 1008 / 144 |
| [puzzle_ext_hard_5x5_02.json](puzzle_ext_hard_5x5_02.json) | 5×5 | 87.8 · Expert (`5212`) | 6 core + 2 ext | A2, E4 | 19/23 | 16/23 | 1185 / 715 | 947 / 380 |
| [puzzle_ext_all_5x5_01.json](puzzle_ext_all_5x5_01.json) | 5×5 | 78.2 · Expert (`6036`) | Đủ cả 9 dạng | A2, E4 | 17/23 | 8/23 | 1613 / 724 | 914 / 150 |
| [puzzle_ext_compound_hard_5x5_01.json](puzzle_ext_compound_hard_5x5_01.json) | 5×5 | 89.3 · Expert (`6251`) | Đủ cả 9 dạng | A2, E4 | 21/23 | 17/23 | 1900 / 1109 | 1492 / 557 |

## Độ phủ và vai trò của Extensions

- Bộ parity bao phủ `EVEN`, `ODD` và đủ 4 loại vùng: hàng, cột, láng giềng, liệt kê trực tiếp.
- Bộ so sánh bao phủ `<`, `>`, `=` cùng các vùng giao nhau và rời nhau.
- Bộ phức hợp (`COMPOUND`) bao phủ đủ 6 toán tử (`AND`, `OR`, `XOR`, `IMPLIES`, `IFF`, `NOT`), trường hợp bọc `COMPARE_COUNT`/`PARITY` và lồng cấp 2.
- Extensions giữ vai trò bắt buộc trong mọi bài: nếu loại bỏ tất cả manh mối extension, mỗi bài đều còn nhiều hơn 1 nghiệm và không chứng minh được bước mở thẻ đầu tiên từ trạng thái ban đầu (`KB_0`).
- Hai bài 5×5 mới (`puzzle_ext_all_5x5_01` và `puzzle_ext_compound_hard_5x5_01`) tích hợp đủ cả **9 loại manh mối** và **4 loại vùng**, đồng thời cho thấy rõ tác dụng giảm quay lui của heuristic `dlis` so với `default` (`724` $\to$ `150` và `1109` $\to$ `557` backtracks).

## Kiểm chứng dữ liệu

Chạy từ thư mục gốc với môi trường đã cài `requirements.txt`:

```bash
python -m pytest tests/test_puzzle_schema.py -q
python -m src.experiments.difficulty --dataset data/puzzles/extensions
```

Bộ kiểm định xác nhận:

- Cấu trúc JSON, tham số, tọa độ, giới hạn tối đa 8 ô cho từng vùng extension và đáp án bí mật thỏa mọi manh mối.
- Toàn bộ manh mối tự xác định đúng một nghiệm duy nhất (không thêm thân phận bí mật làm ràng buộc).
- No-guess loop chỉ sử dụng tri thức công khai; các bài $3\times3$ và $4\times4$ được đối chiếu bằng oracle vét cạn ($2^9$ và $2^{16}$ phép gán), còn các bài $5\times5$ được kiểm định bằng `CNFEncoder` + `DPLLSolver` + `LogicAgent`.
