# Benchmark dataset Griductive

TV5 dùng module này để đo toàn bộ dataset, xuất CSV/Markdown và vẽ hai biểu đồ. Mỗi lần đo chạy trong một tiến trình riêng; các bài được xử lý tuần tự, không chia sẻ phiên chơi hoặc counters.

## Chạy

Từ thư mục gốc, dùng môi trường đã cài `requirements.txt`:

```bash
python -m src.experiments.benchmark --repeats 3 --timeout 5
```

Mặc định quét đệ quy **mọi file JSON** trong `data/puzzles/`, gồm cả `edge_cases/` và `extensions/`. Không tự bỏ trường hợp thất bại hoặc không được hỗ trợ. Đường dẫn và số thứ tự lần đo xác định từng dòng kết quả, kể cả khi các puzzle trùng `puzzle_id`.

Các tùy chọn:

```bash
# Chạy riêng bộ 5×5, xuất sang thư mục khác
python -m src.experiments.benchmark --dataset data/puzzles/5x5 --output /tmp/griductive-5x5 --repeats 5

# Chỉ xuất bảng, không cần import matplotlib
python -m src.experiments.benchmark --no-plots

# Chạy adapter với LogicAgent thật của TV3 (core + extensions)
python -m src.experiments.benchmark --runner logic-agent --output reports/benchmark/logic-agent --repeats 3 --timeout 10

# Hoặc truyền theo dạng module:function
python -m src.experiments.benchmark --runner src.experiments.runners:logic_agent --output reports/benchmark/logic-agent --repeats 3 --timeout 10
```

`--repeats` phải từ 1 trở lên; `--timeout` là số giây dương, hữu hạn. Timeout tính cả thời gian khởi động worker. Thư mục output phải nằm ngoài dataset để các file manifest sinh ra không bị quét như puzzle trong lần chạy sau.

## Runner và trạng thái kết quả

Runner mặc định **`reference-core`** là vòng lặp tham chiếu tối giản chỉ hỗ trợ 6 core clues, dùng `Board`, `GameEngine`, `CNFEncoder`, `VarManager` và DPLL hiện có. Nó chỉ xây KB từ public state, kiểm tra tính nhất quán, duyệt ô chưa mở theo row-major và chứng minh bằng truy vấn phủ định UNSAT trước khi mở thẻ. KB được kiểm tra lại sau mỗi lần mở, kể cả thẻ cuối. Puzzle chứa `PARITY` hoặc `COMPARE_COUNT` được ghi `UNSUPPORTED` ở `reference-core` (không dùng GUI mock hoặc oracle vét cạn thay thế).

Runner **`logic-agent`** (`src.experiments.runners:logic_agent`) bọc `GameEngine` qua proxy chỉ công khai 4 phương thức đọc/mở thẻ (`_PublicEngineProxy`) để cưỡng chế Zero-Knowledge, inject `context.solver` vào `LogicAgent` thật của TV3, và đo cả 13 core puzzles, 3 extension puzzles lẫn 2 edge cases. So với `reference-core`, `logic-agent` có số lượt gọi SAT lớn hơn vì mỗi `LogicAgent.step()` thực hiện thêm truy vấn rút gọn tập manh mối hỗ trợ (`_support`) và xác minh lại trước khi mở thẻ (`_prove`). Không trộn hoặc ghi đè kết quả `reference-core` ở `reports/benchmark/` khi chạy `logic-agent`; luôn xuất ra thư mục riêng như `reports/benchmark/logic-agent/`.

| Status | Ý nghĩa |
| --- | --- |
| `SOLVED` | Mọi thẻ đã mở và KB cuối vẫn SAT |
| `AMBIGUOUS` | KB công khai SAT, còn thẻ úp nhưng không có phán đoán bị ép buộc |
| `INCONSISTENT` | KB công khai UNSAT |
| `UNSUPPORTED` | Runner thiếu hỗ trợ cho ngôn ngữ puzzle |
| `ERROR` | JSON/tham số sai, phán đoán lệch đáp án, adapter lỗi hoặc worker chết |
| `TIMEOUT` | Worker vượt thời gian giới hạn và đã bị kill; batch tiếp tục bài tiếp theo |

`AMBIGUOUS` mô tả trạng thái chơi hiện tại, không phải kết luận kiểm tra nghiệm duy nhất của toàn bộ manh mối. Kiểm định uniqueness của dataset là phép đo riêng, không được cộng vào các SAT calls chơi game.

## Quy ước metrics

| Trường CSV | Cách tính |
| --- | --- |
| `primary_vars` | Số biến chính của KB đã quan sát, bằng N² |
| `aux_vars` | Số biến phụ lớn nhất trong các KB đã rebuild; không cộng dồn các lần rebuild |
| `clauses_initial`, `clauses_final`, `clauses_peak` | Số clauses do encoder sinh cho KB công khai đầu/cuối/lớn nhất, gồm verdict units, trước bước chuẩn hóa/rút gọn của solver; không tính clause giả định dùng truy vấn entailment |
| `sat_calls`, `sat_calls_completed` | Số lần gọi solver đã bắt đầu/đã trả SAT hoặc UNSAT; gồm consistency checks và mọi truy vấn entailment, kể cả truy vấn SAT không chứng minh được ô |
| `decisions`, `propagations`, `backtracks` | Tổng metrics của tất cả SAT calls đã hoàn thành, gồm cả kết quả UNSAT |
| `solver_runtime_ms` | Tổng runtime do solver báo cho các calls đã hoàn thành |
| `initial_revealed`, `final_revealed`, `deduction_steps` | Số thẻ mở đầu/cuối và hiệu của chúng; không tính thẻ mở ban đầu thành bước suy luận |
| `runtime_ms` | Thời gian worker nạp puzzle, mã hóa và suy luận, gồm bookkeeping trong RAM; trừ thời gian ghi checkpoint |
| `checkpoint_io_ms` | Thời gian ghi các checkpoint trước mốc đo cuối, đã trừ khỏi `runtime_ms` |
| `wall_time_ms` | Thời gian phía điều phối, gồm khởi động worker, checkpoint I/O và kết thúc/kill worker |
| `metrics_complete` | `true` khi runner kết thúc và counters đầy đủ; `false` cho unsupported, error, timeout |

Runtime không tính xuất bảng/vẽ đồ thị. Phép đo có bookkeeping nên dùng thêm `solver_runtime_ms` khi phân tích riêng thuật toán SAT. Trên `TIMEOUT`, counters và `runtime_ms` chỉ phản ánh checkpoint gần nhất; SAT call đang chạy chưa có decisions/propagations/backtracks để cộng. Nếu worker chưa kịp khởi động, `runtime_ms` để trống và chỉ `wall_time_ms` có giá trị.

CSV dùng ô trống, Markdown dùng `n/a` cho chỉ số chưa có. `sat_calls=0` ở một trial unsupported chỉ có nghĩa chưa gọi SAT, không có nghĩa solver đã đo và đạt chi phí bằng 0.

Trung bình và độ lệch chuẩn mẫu chỉ lấy các trial `SOLVED` có metrics đầy đủ; báo cáo vẫn hiển thị mọi outcome và mẫu số. Biểu đồ thời gian gộp theo runner/kích thước, error bars là SD của các trial thành công (gồm cả khác biệt giữa puzzle và lần lặp), không phải khoảng tin cậy hay kết quả cho các bài thất bại.

## File kết quả

Mặc định lưu tại `reports/benchmark/` (được gitignore):

- `benchmark_results.csv`: mỗi puzzle/lần lặp một dòng, gồm toàn bộ metrics và nguyên nhân lỗi.
- `benchmark_results.md`: tổng hợp theo runner/dataset/kích thước, bảng chi tiết, ảnh biểu đồ.
- `img/runtime_by_size.png`: biểu đồ 2 panel tách riêng nhóm `core` và `extensions`, hiển thị mean runtime (tách phần DPLL solver vs encoding/Python overhead), chấm phân bố từng puzzle (trung bình theo bài, không đè repeats) và mean SAT calls.
- `img/propagations_vs_backtracks.png`: biểu đồ 2 panel (`Propagations vs decisions` và `Propagations vs backtracks` dùng trục `symlog` khi có outlier), mỗi điểm đại diện cho 1 puzzle duy nhất kèm nhãn các bài tiêu biểu.
- `manifest.json`: cấu hình, phiên bản Python/matplotlib, hệ điều hành, git commit/trạng thái dirty và SHA-256 các source module liên quan. SHA-256 từng puzzle nằm trong CSV.

Có thể vẽ lại biểu đồ từ CSV có sẵn hoặc tạo ảnh so sánh đa runner (`compare_runners.png`) mà không cần chạy lại benchmark:

```bash
python -m src.experiments.reporting --replot reports/benchmark/logic-agent/benchmark_results.csv --output reports/benchmark/logic-agent/img
python -m src.experiments.reporting --compare reports/benchmark/benchmark_results.csv reports/benchmark/logic-agent/benchmark_results.csv --output reports/benchmark/compare_runners.png
```

Bảng được cập nhật sau từng trial bằng thay thế file tạm; các dòng đã hoàn thành vẫn còn nếu lần đo sau bị gián đoạn. Checkpoint của worker cũng dùng thay thế nguyên tử. Chạy lại cùng output sẽ thay các kết quả cũ và xóa hai ảnh cũ do benchmark sinh ra để tránh đọc nhầm đồ thị.

Exit code 0 nghĩa là batch và báo cáo đã hoàn thành, **không** có nghĩa mọi puzzle đều SOLVED; đọc cột status. Exit code 2 dùng cho cấu hình sai hoặc lỗi tạo báo cáo/biểu đồ; CSV và bảng trung gian vẫn được giữ nếu plot thất bại. Ctrl+C dừng worker đang chạy, giữ các dòng đã hoàn thành, ghi manifest `INTERRUPTED` và trả exit code 130.

Ảnh PNG có thể đưa vào `img/` của báo cáo Prism. Module chỉ xuất file local, không tự tải lên Prism.

## Điểm nối cho TV3/TV2

Adapter là hàm import được với chữ ký `run(context: BenchmarkContext) -> str`; truyền bằng `--runner module:function`. Nó chạy trong worker riêng cho mỗi trial.

1. Dùng `context.document` (JSON đã nạp) hoặc `context.path` để khởi tạo Engine; chỉ truyền public state cho LogicAgent.
2. Inject `context.solver` vào mọi đường gọi SAT của agent. Có thể gán `context.solver.delegate` thành solver đã cấu hình heuristic; dùng tên adapter khác nhau cho các cấu hình cần so sánh.
3. Gọi `context.observe_state(engine.get_public_state())` trước suy luận và sau mỗi lần mở thẻ.
4. Với mỗi public KB, gọi `context.observe_kb(formula, primary_vars=..., aux_vars=...)` trước các SAT calls.
5. Trả `SOLVED`, `AMBIGUOUS` hoặc `INCONSISTENT`. Báo thiếu capability bằng `UnsupportedPuzzleError`; lỗi khác để raise bình thường. Không gọi uniqueness/hint phụ ngoài vòng lặp đo, trừ khi ghi rõ đó là một runner khác.

Framework kiểm tra các metrics bắt buộc, số SAT calls hoàn thành và số thẻ khi báo SOLVED. Runner `logic-agent` (`src.experiments.runners:logic_agent`) sử dụng trực tiếp interface `LogicAgent(engine, solver=context.solver)` của TV3.

## Kiểm thử

```bash
python -m pytest tests/test_benchmark.py -q
```

Test bao phủ toàn bộ core dataset, edge cases, unsupported extensions, tổng metrics SAT/UNSAT, checkpoint I/O, manh mối cuối mâu thuẫn, hard timeout và tiếp tục batch, reset giữa các lần lặp, xuất CSV/Markdown, biểu đồ headless và dữ liệu rỗng. Các test dùng adapter timeout giả lập riêng, không sửa solver/engine của thành viên khác.

## Đánh giá độ khó & Sinh bộ dữ liệu (`difficulty.py`, `puzzle_generator.py`)

Cả hai module dùng **100% Python thuần + `CNFEncoder`, `DPLLSolver`, `Board`, `GameEngine`, `LogicAgent` của chính đồ án** (tuyệt đối không dùng bộ giải SAT/CP bên ngoài như `ortools`, `pysat`, `z3`):

- `python -m src.experiments.difficulty --dataset data/puzzles --output reports/benchmark/difficulty_report.md`: chấm điểm độ khó `0–100` (`Easy`/`Medium`/`Hard`/`Expert`), tỷ lệ bước ghép đa manh mối (`multi_clue_ratio`), bước phi-Unit-Propagation (`non_up_ratio`), số đợt mở thẻ song song (`waves`) và đối chiếu `default` vs `dlis`.
- `python -m src.experiments.puzzle_generator`: sinh câu đố theo quy trình 5 pha cho bài toán mở thẻ tăng dần (tạo ground truth $\to$ sinh kho manh mối $\to$ chọn chuỗi manh mối bằng phân rã biên chính xác ép `multi-clue` & `non-UP` + đóng nghiệm duy nhất toàn cục $\to$ chấm điểm độ khó $\to$ kiểm định vết gợi ý).
