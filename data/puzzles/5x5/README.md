# Bộ puzzle 5×5 — Phase 2

Bảy puzzle chuẩn dùng 6 loại manh mối cốt lõi, theo [schema dùng chung](../../../docs/context/puzzle_schema.md). Mỗi file có 25 ô theo row-major, tên nhân vật sắp theo bảng chữ cái, đủ hai thân phận, đủ 6 loại manh mối cốt lõi (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`) và 4 loại vùng (`ROW`, `COL`, `NEIGHBORS`, `EXPLICIT`). Mỗi vùng được dùng trong bộ này có tối đa 8 ô.

Lộ trình tăng dần theo độ khó: `puzzle_5x5_01`–`03` là các bài nền/Medium gốc giúp làm quen tuần tự từ 0 đến vài bước quay lui, còn từ `puzzle_5x5_04` đến `puzzle_5x5_07` được sinh bằng bộ sinh 5 pha thuần Python ([`src/experiments/puzzle_generator.py`](../../../src/experiments/puzzle_generator.py)) nhằm ép ghép nhiều manh mối (`multi-clue`) và suy luận phi-Unit-Propagation (`non-UP`), đồng thời giữ thời gian giải thực tế gọn dưới 1 giây.

| Puzzle | Điểm / Mức (Seed) | Ô mở ban đầu | Multi ≥ 2 | Non-UP | Default Dec/BT | DLIS Dec/BT | Đặc điểm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [puzzle_5x5_01.json](puzzle_5x5_01.json) | 45.4 · Medium (thủ công) | A1, B1, C1 | 0/22 | 0/22 | 3 / 0 | 3 / 0 | Bài nền cơ bản: mỗi bước chỉ cần 1 manh mối, Unit Propagation xử lý gần như toàn bộ |
| [puzzle_5x5_02.json](puzzle_5x5_02.json) | 50.2 · Medium (gốc) | A1, B1 | 6/23 | 0/23 | 189 / 2 | 200 / 0 | Cầu nối bậc trung: 26% bước ghép đa manh mối, 2 backtracks trên `default` |
| [puzzle_5x5_03.json](puzzle_5x5_03.json) | 54.4 · Medium (gốc) | A1, B1 | 8/23 | 0/23 | 502 / 160 | 576 / 1 | 2 bước cần ≥ 3 manh mối đồng thời; `dlis` giảm quay lui từ 160 xuống 1 |
| [puzzle_5x5_04.json](puzzle_5x5_04.json) | 67.3 · Hard (`4943`) | B1, E4 | 12/23 | 6/23 | 1340 / 715 | 829 / 62 | 26% Non-UP, 2 bước Deep ≥ 3, 715 backtracks trên `default` |
| [puzzle_5x5_05.json](puzzle_5x5_05.json) | 72.4 · Hard (`5123`) | A1, E5 | 16/23 | 4/23 | 1010 / 313 | 700 / 36 | Stress test core: điểm 72.4 Hard, 70% bước ghép đa manh mối, 313 backtracks trên `default` |
| [puzzle_5x5_06.json](puzzle_5x5_06.json) | 67.9 · Hard (`4742`) | A1, D4 | 15/23 | 3/23 | 1456 / 596 | 641 / 20 | 100% Non-RM, 9 đợt mở thẻ, giảm mạnh quay lui từ 596 xuống 20 trên `dlis` |
| [puzzle_5x5_07.json](puzzle_5x5_07.json) | 63.2 · Hard (`4804`) | A2, E4 | 14/23 | 2/23 | 673 / 133 | 693 / 10 | 3 bước cần ≥ 3 manh mối đồng thời; chênh lệch quay lui mạnh giữa `default` và `dlis` |

*Ghi chú:* Các số liệu `Dec/BT` được đo trực tiếp trên `LogicAgent` + `DPLLSolver` (bao gồm cả truy vấn `_support` và `_prove`) qua `python -m src.experiments.difficulty`.

## Kiểm chứng dữ liệu

Chạy từ thư mục gốc với môi trường đã cài `requirements.txt`:

```bash
python -m pytest tests/test_puzzle_schema.py -q
python -m src.experiments.difficulty --dataset data/puzzles/5x5
```

Bộ test kiểm tra:

- Cấu trúc JSON, tọa độ và tính đúng của mọi manh mối với đáp án bí mật.
- Độ phủ 6 loại manh mối và 4 loại vùng trong từng puzzle.
- Toàn bộ manh mối tự xác định một nghiệm duy nhất: tìm model đầu bằng DPLL, chặn phép gán các biến chính rồi xác nhận UNSAT (không thêm unit clauses từ đáp án bí mật hay ô mở ban đầu).
- Giải hết bằng no-guess loop chỉ dùng tri thức công khai `KB_t` qua `GameEngine` và `LogicAgent`.
