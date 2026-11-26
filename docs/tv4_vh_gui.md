# TV4 — Võ Nguyễn Việt Hoàng (24120249) | GUI & Media Lead

- **Git Branch:** `feature/gui-app`
- **Vai trò tổng quát:** Kỹ sư Giao diện đồ họa (GUI/UX) & Chủ trì sản xuất Video Thuyết minh (10% tổng điểm).
- **Trách nhiệm xuyên suốt đồ án:**
  - **Code:** Thiết kế và cài đặt ứng dụng Desktop GUI trực quan bằng Python/PySide6 (`>=6.6,<7`), hỗ trợ chơi thủ công, hiển thị lỗi phán đoán (`NOT_PROVABLE`, `CONTRADICTED`), highlight vùng manh mối, nút `Hint` và hoạt ảnh `Auto Solve`.
  - **Video & Báo cáo:** Chủ trì quay, thuyết minh/phụ đề và dựng Video Demo (5–10 phút, upload Google Drive công khai); chụp ảnh giao diện chất lượng cao cho báo cáo LaTeX.

---

<!-- ====================================================================== -->
<!-- CẬP NHẬT PHASE MỚI Ở NGAY BÊN DƯỚI DÒNG NÀY (TOP-DOWN)                -->
<!-- Khi sang Phase mới, thêm `---` và `## Phase X` ở phía trên Phase cũ    -->
<!-- Không xóa comment này                                                  -->
<!-- ====================================================================== -->

## Phase 2: Tích hợp Backend Thật (GameEngine & LogicAgent), Highlight Extensions & Tư liệu Báo cáo

- **Deadline:** **Thứ Bảy, 21/11/2026 — 23:59** _(CODE FREEZE TOÀN BỘ DỰ ÁN)_
- **Ghi nhận tiến độ:** _Hoàng đã hoàn thành vượt tiến độ phần lớn kiến trúc GUI ngay từ Phase 1 (full responsive layout, Dark/Light theme, 56 avatars cắt nền, Menu, Settings, Dialogs, và controller 6 methods chuẩn). Vì vậy, khối lượng task Phase 2 của Hoàng được phân bổ **nhẹ hơn** các bạn khác, tập trung chủ yếu vào việc kết nối Backend thật và chuẩn bị tư liệu cho Phase 3 (Video Demo)._
- **Mục tiêu Phase 2:** Chuyển đổi từ `mock_backend.py` sang `RealBackend` kết nối trực tiếp với `GameEngine` và `LogicAgent` của TV3, bổ sung tính năng highlight 2 màu cho manh mối `COMPARE_COUNT`, chụp ảnh giao diện chất lượng cao cho Báo cáo LaTeX, và lên kịch bản quay Video Demo.

### 1. Các file liên quan trong Phase 2

- `src/gui/core/` (hoặc `src/gui/app.py`) — Chuyển đổi sang `RealBackend` gọi `GameEngine` và `LogicAgent`.
- `src/gui/widgets/` — Bổ sung highlight 2 màu phân biệt khi click vào manh mối `COMPARE_COUNT`.
- Hình ảnh tư liệu GUI tải lên thư mục `img/` trên trang Prism (hoặc gửi TV1/TV5 chèn vào Báo cáo LaTeX).

### 2. Chi tiết nhiệm vụ & Định hướng triển khai (Task tinh gọn)

#### A. Ghép nối Backend Thật (RealBackend)

1. **Thay thế Mock bằng Real:** Trong `src/gui/core/` (hoặc nơi định nghĩa `GameBackend`), tạo `RealBackend` kế thừa hoặc thay thế `MockBackend`.
2. **Ánh xạ 6 hàm chuẩn đã có:**
   - `load(path)`: Gọi `Board.from_json(path)` và khởi tạo `GameEngine`, `LogicAgent`.
   - `get_public_state()`: Gọi `engine.get_public_state()`.
   - `restart()`: Gọi `engine.restart()`.
   - `apply_verdict(coord, role)`: Gọi `agent.verify_or_apply_verdict(coord, role)` hoặc `engine.apply_proved_verdict()`. Bắt lỗi `NOT_PROVABLE` hoặc `CONTRADICTED` để hiển thị banner cảnh báo như Phase 1.
   - `hint()`: Gọi `agent.hint()`, làm nổi bật ô được gợi ý và clue liên quan.
   - `auto_solve_step()`: Gọi `agent.step()`, tự động lật thẻ tiếp theo trên bàn cờ.
3. **Giữ nguyên Worker Thread:** Cơ chế chạy ngầm qua `QThread` / `Worker` đã làm rất tốt ở Phase 1 cần tiếp tục giữ nguyên để khi giải các lưới lớn ($4\times4, 5\times5$), GUI không bị khựng/lag.

#### B. Highlight Trực quan cho 2 Extensions (TV1 & TV2)

Đọc cấu trúc JSON và quy tắc vùng tại [schema dùng chung](context/puzzle_schema.md), mục 6: `PARITY.params` chứa `region_type`, `region_value`, `parity`; `COMPARE_COUNT.params` chứa `region_1`, `op`, `region_2`.

- Khi người dùng click vào manh mối `COMPARE_COUNT(region_1, op, region_2)`:
  - Highlight đồng thời hai vùng. `region_1` dùng viền xanh dương nét liền và `region_2` dùng viền tím nét đứt.
  - Với ô thuộc cả hai vùng, hiển thị dấu hiệu kết hợp để nhận biết cả hai tập; giữ riêng hai vùng trong adapter.
- Khi click vào manh mối `PARITY(region, parity)`: Highlight vùng tương tự các manh mối đếm thông thường.

#### C. Chụp ảnh Giao diện & Chuẩn bị Kịch bản Video Demo

1. **Ảnh chụp Báo cáo:** Chụp các ảnh màn hình sắc nét:
   - Giao diện bàn cờ $3\times3, 4\times4$ ở chế độ Dark và Light.
   - Trạng thái các thẻ bài (Úp mặt, Criminal đỏ, Innocent xanh).
   - Banner thông báo lỗi `NOT_PROVABLE` và `CONTRADICTED`.
   - Hoạt ảnh khi đang `Auto Solve` và khi hoàn thành `SOLVED`.
   - Tải ảnh vào thư mục `img/` trên trang Prism để TV1 và TV5 chèn vào bài viết.
2. **Kịch bản Video Demo (Chuẩn bị cho Phase 3 — 10% điểm):**
   - Lên outline kịch bản quay video (thời lượng 5–10 phút).
   - Các cảnh quay dự kiến: Giới thiệu giao diện $\to$ Chơi thủ công (đoán sai bắt lỗi, đoán đúng lật thẻ) $\to$ Bấm Hint $\to$ Chạy Auto Solve tự động giải bàn cờ.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình?:**
  - **TV3 (Phạm Anh Tuấn):** Đã bàn giao `LogicAgent` và `AgentBackend`. Hai lỗi adapter phát hiện khi review được ghi ở checklist bên dưới.
- ⚠️ **Mình có đang block ai không?:**
  - TV4 gửi ảnh giao diện cho TV1 & TV5 đưa vào Báo cáo LaTeX.
- 🛡️ **Quy tắc cô lập vùng code:**
  - TV4 tiếp tục thao tác độc lập trong `src/gui/`.

---

### 4. Checklist hoàn thành Phase 2 (Rút gọn)

- [x] Dùng `AgentBackend` của TV3 làm backend mặc định qua 6 hàm chuẩn. Load, New Game và `--real-puzzle` đi qua worker. Preset và Custom hỗ trợ 3×3, 4×4, 5×5.
- [x] Smoke Qt offscreen với Agent thật đã qua 16 puzzle chính thức, gồm phán đoán, Hint, Step, Auto Solve, Restart, Load lỗi, preset và Custom.
- [x] Highlight hai màu cho `COMPARE_COUNT`, hiển thị cả hai viền ở ô giao nhau. `PARITY` highlight một vùng. Đã kiểm tra Dark và Light trong smoke.
- [ ] Bàn giao bộ ảnh GUI lên `img/` trên Prism hoặc gửi TV1/TV5. Công cụ capture đã xuất ảnh cục bộ, gồm banner lỗi, Auto Solve, SOLVED và highlight hai vùng.
- [ ] Soạn thảo dàn ý kịch bản Video Demo cho Phase 3.

**Còn mở sau review:** Nghiệm thu tương tác desktop với TV5. Adapter TV3 hiện gán avatar theo vị trí ô và có thể báo `SOLVED` nếu manh mối mở cuối cùng làm tri thức công khai mâu thuẫn. Loader engine yêu cầu JSON UTF-8 theo thứ tự row-major. Fixture Phase 1 đã xuất và JSON có BOM cần chuyển đổi trước khi nạp. Các mẫu puzzle chính thức đều qua smoke.

> 💡 **Nhắc nhở:** Sau khi hoàn thành toàn bộ checklist trên, tiến hành tạo Pull Request từ `feature/gui-app` vào `develop` để chốt Code Freeze trước **23:59 Thứ Bảy, 21/11/2026**.

---

## Phase 1: Thiết kế Layout & Xây dựng Khung Giao diện Cơ bản (Mock UI)

- **Deadline:** **Thứ Bảy, 14/11/2026 — 23:59** _(Chốt tiến độ T7 hàng tuần)_
- **Mục tiêu Phase 1:** Lên bản phác thảo bố cục (_wireframe_) và cài đặt thành công cửa sổ ứng dụng chạy được độc lập (`python -m src.gui.app`), hiển thị đẹp mắt bàn cờ lưới $N \times N$ ($3\times3, 4\times4, 5\times5$), bảng danh sách manh mối và cụm nút điều khiển sẵn sàng để kết nối vào `GameEngine` & `LogicAgent` ở Phase 2.

### Rà soát Phase 1 theo review 10/11 (cập nhật 11/11/2026)

- [x] Task 1: Loader dùng duy nhất cấu trúc `puzzle_id`, `size`, `cells`; ánh xạ `role` → nghề nghiệp, `description` → nội dung clue, `secret_role` → verdict chữ thường. Chỉ công khai verdict và clue của ô có `is_revealed_initially=true` trong KB₀.
- [x] Kiểm chứng trực tiếp đủ 6 loại clue và 4 vùng theo quy ước `params` trong `docs/tv5_td_qa.md`; 3 fixture GUI 3×3/4×4/5×5 đã chuyển schema, nạp và Auto Solve tới `SOLVED`, Restart trả đúng KB₀.
- [ ] Nghiệm thu toàn bộ puzzle chính thức 3×3/4×4 trên GUI: dữ liệu TV5 và [schema dùng chung](context/puzzle_schema.md) đã có trong checkout. Không coi việc kiểm tra fixture GUI là nghiệm thu dữ liệu TV5.
- [x] Task 2: Xóa launcher gốc, `requirements-dev.txt`, `src/gui/PLAN.md`, `src/gui/IMPLEMENTATION.md`; gộp hướng dẫn cần thiết vào `src/gui/README.md`. `README.md` và `requirements.txt` gốc đã giống hệt local `develop`, không cần đổi nội dung. Lưu ý baseline `develop` hiện đã có phần GUI và PySide6 trong hai file này.
- [x] Task 3: Xóa toàn bộ `tests/gui/` (14 module test và `__init__.py`); giữ duy nhất smoke nhẹ `src/gui/tools/smoke_gui.py`, không phụ thuộc pytest-qt, tự dùng offscreen khi không có display. Smoke đã qua navigation, Load 3×3/4×4/5×5, highlight, Dark/Light, Hint, Step, Restart; không sinh ảnh hay báo cáo trong repo.
- [x] Task 4: Giữ `mock_backend.py`, `mock_entailment.py`, `puzzle_factory.py` để demo độc lập và đóng băng sau thay đổi schema/rút gọn. Đối chiếu Git xác nhận `mock_entailment.py`, `core/backend.py` (6 hàm) và worker `core/game_controller.py` không đổi. Phase 2 thay mock bằng GameEngine + LogicAgent của TV3.
- [x] Task 5: Cập nhật hai tài liệu có sẵn, tick đúng bằng chứng kiểm chứng; ghi quyết định PySide6, trang ngoài phase, cách chạy, smoke và đóng băng mock. App/smoke/media đã chạy qua; xem mục 5–6 để biết phần còn chờ TV5/Hoàng.

Quyết định rút gọn Task 1: bỏ loader mock cũ và việc sinh đáp án dự phòng khi đọc file; không giữ `provable_order` không có nơi dùng. Factory giữ một clue cho mỗi ô để xuất đúng schema. Bỏ lượt mô phỏng khi load vốn chỉ ghi `_notice` không được đọc và bỏ trạng thái mock thừa. Không thêm thuật toán suy luận.

### 1. Các file liên quan trong Phase 1

- `src/gui/app.py` — Lớp `GriductiveApp` dựng giao diện hoàn chỉnh phần hiển thị và dữ liệu giả lập (mock data) để test UX.
- Thư viện đã chọn: `PySide6>=6.6,<7`. TV5 quản lý dependency chung; TV4 chỉ đối chiếu `requirements.txt` với `develop`, không tự thêm hay đổi phiên bản.

### 2. Chi tiết nhiệm vụ & Định hướng triển khai

#### A. Bố cục màn hình chính đề xuất (Responsive cho $3\times3, 4\times4, 5\times5$)

Chia cửa sổ thành 3 khu vực trực quan:

1. **Thanh điều khiển trên cùng (Top Toolbar):**
   - Các nút bắt buộc theo đề bài: `Load` (chọn file puzzle JSON), `Restart`, `Hint`, `Auto Solve` (có thể thêm nút `Step` hoặc thanh tốc độ delay).
   - Nhãn hiển thị tên màn chơi hiện tại và tiến độ (vd: `Solved: 3/9`).
2. **Khu vực Bàn cờ trung tâm (Left/Center Grid Panel):**
   - Nhãn cột ở phía trên (`A`, `B`, `C`, ...) và nhãn hàng bên trái (`1`, `2`, `3`, ...).
   - Mỗi ô là một thẻ bài (Card Widget) hiển thị:
     - Tọa độ (`A1`), Tên nhân vật (`Alice`), Nghề nghiệp (`Doctor`).
     - Trạng thái trực quan bằng màu sắc:
       - **Úp mặt (Hidden):** Màu xám/trung tính, hiển thị ký hiệu `?` hoặc 2 nút bấm nhanh `CRIMINAL` / `INNOCENT` (hoặc click vào thẻ để mở popup/panel chọn phán đoán).
       - **Criminal:** Màu đỏ nhạt/cam đậm + icon/nhãn `[CRIMINAL]`.
       - **Innocent:** Màu xanh lá/xanh dương + icon/nhãn `[INNOCENT]`.
     - **Hỗ trợ Highlight viền/nền:** Tạo sẵn hàm `highlight_cells(coords: list[str])` để đổi màu viền nổi bật (ví dụ viền vàng/tím) cho danh sách các ô được truyền vào.
3. **Bảng Manh mối & Nhật ký (Right Panel):**
   - Danh sách các manh mối đã mở (`Revealed Clues`): Mỗi dòng hiển thị mã tọa độ sở hữu manh mối (`[A1]`) và nội dung mô tả. Khi click vào 1 dòng manh mối, gọi `highlight_cells(...)` để làm nổi bật các ô thuộc vùng liên quan!
   - Khu vực thông báo trạng thái / Deduction Trace (Status Banner & Log Box): Hiển thị thông báo rõ ràng khi phán đoán đúng hoặc bị từ chối (`NOT_PROVABLE` màu vàng/cam, `CONTRADICTED` màu đỏ cảnh báo).

#### B. Phát triển độc lập với Mock Data trong Phase 1

- Trong Phase 1, `GameEngine` và `LogicAgent` chưa ghép nối xong, em hãy tạo một hàm/biến `MOCK_PUZZLE_STATE` ngay trong test/demo của `app.py` (hoặc nạp 1 file JSON mẫu của TV5) để tự kiểm tra việc vẽ lại bàn cờ khi thay đổi kích thước $3\times3 \to 4\times4 \to 5\times5$, kiểm tra click manh mối có highlight đúng các ô không, và đảm bảo giao diện không bị tràn chữ.

---

### 3. Ma trận Phụ thuộc & Tránh xung đột (Blockers & Dependencies)

- ⏳ **Ai đang block mình? (Cần nhắc ai?):**
  - **TV5 (Lê Tấn Dũng):** Cần cấu trúc JSON câu đố hoặc 1 file `sample_3x3.json` sớm để biết các trường dữ liệu cần hiển thị lên thẻ bài.
    - 👉 **Hành động:** Nhắc TV5 gửi mẫu file JSON trước **23:59 Thứ Ba, 09/11**.
  - **TV3 (Phạm Anh Tuấn):** Cần thống nhất danh sách tên hàm mà GUI sẽ gọi vào `GameEngine` (như `get_public_state()`, `restart()`, `apply_proved_verdict()`).
    - 👉 **Hành động:** Trao đổi nhanh với TV3 trong 2 ngày đầu để chốt tên hàm.
  - 💡 **Chiến lược tự giải phóng (Không bị kẹt):** Dùng `MOCK_DATA` tự tạo trong `app.py` để dựng giao diện trước 100%, không cần chờ TV3 hay TV2 viết xong backend!
- ⚠️ **Mình có đang block ai không?:**
  - Trong **Phase 1 & Phase 2:** TV4 **không block ai** vì GUI là tầng trên cùng.
  - Sang **Phase 3 (Tuần 3):** TV4 là **ĐẦU MỐI QUAN TRỌNG CỦA CẢ NHÓM VỀ VIDEO DEMO (10 điểm)**. TV4 cần chuẩn bị sẵn kịch bản quay màn hình ngay từ cuối Phase 2 khi code vừa freeze.
- 🛡️ **Quy tắc cô lập vùng code (Tránh Merge Conflict):**
  - TV4 **chỉ làm việc** trong `src/gui/`.
  - Nếu quyết định dùng thêm thư viện ngoài (như `customtkinter`), hãy nhắn TV5 thêm vào `requirements.txt`, không tự ý sửa file requirements hoặc engine của bạn khác.

---

### 4. Checklist hoàn thành Phase 1

- [x] Chọn và triển khai PySide6 (`>=6.6,<7`); việc liên hệ nhóm do Hoàng thực hiện ở mục bên dưới.
- [ ] Nhắc TV5 gửi file puzzle JSON mẫu và chốt interface hàm gọi với TV3.
- [x] Thiết kế và vẽ được lưới bàn cờ động thích ứng với cả $N=3, 4, 5$, đầy đủ nhãn cột (`A, B, ...`) và nhãn hàng (`1, 2, ...`).
- [x] Hiển thị thẻ bài đầy đủ 3 trạng thái: Úp mặt, Criminal, Innocent (kèm tên, nghề nghiệp, tọa độ).
- [x] Dựng khu vực danh sách manh mối công khai; cài đặt hàm `highlight_cells(coords)` khi click vào manh mối.
- [x] Dựng đầy đủ các nút bấm điều khiển (`Load`, `Restart`, `Hint`, `Auto Solve`) và khung hiển thị thông báo (`NOT_PROVABLE`, `CONTRADICTED`, `SOLVED`).
- [x] `python -m src.gui.app` khởi động được ở Qt offscreen; smoke kiểm chứng 3×3/4×4/5×5, màn hình chính và điều khiển. Đã xem ảnh 3×3 Dark, 5×5 Light; thao tác desktop thực tế cần Hoàng kiểm tra trên máy có display.

> 💡 **Ghi chú:** Đã hoàn tất merge PR #5 vào `develop`.

### 5. Quyết định kỹ thuật và bằng chứng nghiệm thu (11/11/2026)

- Cách chạy duy nhất được hướng dẫn: `python -m src.gui.app`; Python 3.10+, `PySide6>=6.6,<7`. Không thêm dependency hoặc thay đổi requirements so với local `develop`.
- Đã giữ Menu, Settings, Themes (Dark/Light/System), Avatars (56 ảnh), Help, About, pause/result dialog, custom board 2–7, trace export và phím tắt. Đây là các phần ngoài khung tối thiểu Phase 1 đã triển khai; không mở rộng thêm tính năng trong lượt dọn dẹp.
- `GameBackend` giữ 6 hàm `load`, `get_public_state`, `restart`, `apply_verdict`, `hint`, `auto_solve_step`. Worker bất đồng bộ và deepcopy giao dịch giữ nguyên; public state không chứa clue hay verdict ẩn.
- Rút gọn loader/mock: một schema JSON, một clue mỗi ô; bỏ fallback sinh đáp án, metadata thứ tự không dùng và lượt suy diễn chỉ phục vụ notice không được hiển thị. `mock_entailment.py` giữ nguyên byte; mock đóng băng cho Phase 1.
- Test GUI đã xóa khỏi repo nhóm. Chỉ giữ smoke nhẹ `src/gui/tools/smoke_gui.py`, không dùng pytest-qt; tự dùng offscreen khi không có display. Các test ngoài `tests/gui/` không sửa.
- Kiểm chứng: đủ 6 loại clue, 4 vùng, ánh xạ nghề nghiệp/nội dung/verdict và KB₀; fixture GUI 3×3/4×4/5×5 Auto Solve tới `SOLVED`, Restart và round trip; 25 payload lỗi + 3 JSON lỗi giữ nguyên phiên chơi; BOM và reload sạch support đều qua.
- Smoke headless đã qua navigation, Load 3×3/4×4/5×5, highlight, đổi Dark/Light giữ trạng thái, Hint, Step, Restart. `python -m pytest tests -q -p no:cacheprovider`: 4 passed; đây là 4 test placeholder của nhóm, không thay thế nghiệm thu engine hay dữ liệu TV5.
- `capture_all_screenshots.py` đã xuất 30 PNG ở 2560×1600 (2×), gồm bàn 3×3/4×4/5×5 và highlight trong cả Dark/Light; output kiểm chứng nằm trong `/tmp`, không thêm file vào repo.
- Khi xem ảnh đã sửa gọn clue đè nghề nghiệp trên thẻ, màu chữ được chốt quá sớm lúc import, và màu toolbar không đổi đầy đủ theo theme (`widgets/card_widget.py`, `widgets/toolbar.py`). Bỏ hàm vẽ preview rỗng; clue chỉ ẩn trên thẻ quá nhỏ không đủ chỗ, nội dung vẫn có trong tooltip/popover. Công cụ chụp bỏ chọn trước khi kích hoạt clue để ảnh highlight không vô tình tắt vùng đang chọn.

### Cập nhật giao diện TV4 (24/11/2026)

- Dark và Light dùng cùng hệ thiết kế Warm Editorial, với bảng màu, font, độ tương phản và lệnh xuất ảnh trong [README GUI](../src/gui/README.md).
- Toàn bộ mặt thẻ dùng chung phép biến đổi khi lật. Mặt đã mở xuất hiện tại điểm giữa. Kiểm tra offscreen bao gồm frame ở 5 mốc, cửa sổ tối thiểu và dọn animation khi đổi theme, tải bàn hoặc Restart.
- Smoke giải hết 23 puzzle chính thức được engine hỗ trợ, gồm 16 bài gốc và 7 bài bổ sung. Bốn fixture `COMPOUND` kiểm tra đường dẫn báo lỗi tải và giữ phiên chơi. TV4 và TV5 còn bước nghiệm thu chuyển động trên desktop thật.

### GUI khối nổi — Đợt 1 & Đợt 2

- Bàn cờ dùng độ dày làm tín hiệu tiến độ. Thẻ úp có đáy đặc 4 px, vòng focus bàn phím bao trọn cả mặt lẫn đáy ở mọi trạng thái. Khi lật, cả đáy và mặt đi chung phép biến đổi và mặt đã mở nằm phẳng.
- San hô dùng cho thao tác chính và focus (`DARK_THEME.accent_border` `#9F645C` đạt $\ge 3.0:1$ so với mọi bề mặt tối). Hint giữ hổ phách, Criminal có đỏ rượu và biểu tượng riêng. [Token màu và phép đo](../src/gui/README.md#tactile-editorial-theme).
- Hộp thoại modal (`ConfirmDialog`, `ResultDialog`, Settings trong Pause) dùng `RaisedDialog` frameless nền trong suốt kèm scrim làm tối cửa sổ cha và đáy 8 px; tự dự phòng khung chuẩn khi không có compositor.
- Cấu trúc panel nhiều lớp Đợt 2: `PanelHeader` (mono hoa + kẻ mảnh) và trạng thái hướng dẫn khi ít clue; thanh công cụ dọc bên trái bàn cờ (Hint, Step, Auto Solve lún + san hô khi chạy, Restart) tự thu gọn ngang ở cửa sổ hẹp; thanh tiến độ chia $N$ đoạn (`9/16/25`) kèm chip thống kê mono; `HomeHero` minh họa 3 lớp bằng dữ liệu mẫu; `HintConnectorOverlay` nối đường hổ phách không chặn chuột từ clue tới ô đích; `ToggleSwitch` và `SegmentedControl` ở Settings giữ nguyên khóa `SettingsStore`; nền chấm mờ cache theo kích thước cùng tick mark hàng/cột.

### Cập nhật màn hình tiêu đề TV4 (25/11/2026)

- Dark dùng đáy đặc tối hơn cho nút phụ, thẻ úp, panel và dialog. Độ dày và phép biến đổi của thẻ lật giữ nguyên.
- Menu chính dùng cột chữ căn giữa với điều hướng ↑/↓, Tab, Enter và Space. Chuột và bàn phím chia sẻ một mục chọn có viền san hô. Chọn puzzle, How to Play, Settings và About dùng tiêu đề serif căn giữa, khối nổi và hạt nền tĩnh trong Dark. VHS động chỉ chạy ở Home. Light dùng nền be phẳng.
- **Auto-solve delay** được chỉnh và lưu trong Settings, kể cả khi mở Settings từ Pause. About hiển thị tên, MSSV và phân công của năm thành viên theo README gốc.
- Bộ chụp báo cáo xuất menu sạch ở ba kích thước. Thêm `--include-retro` để lấy riêng `home-retro-dark.png`. Xem [README GUI](../src/gui/README.md#verification-and-media).

### Hai chế độ bề mặt Noir và Cute (25/11/2026)

- Dark Noir dùng depth 0, viền 1 px và bo thẻ/panel/ô nhập 6/8/4 px. Thẻ úp dùng viền sáng và bốn dấu góc để phân biệt trong ảnh xám. Hover đổi viền san hô, press làm nền tối. Hạt và scanline tĩnh nằm sau mọi trang Dark. Bàn cờ có nền riêng. VHS động theo công tắc Retro effect trên Home.
- Light Cute dùng depth 4/6/8 px, bo thẻ/panel/ô nhập 6/8/5 px, nút thường 8 px. Nút gạt và bộ chọn giữ độ bo cũ. Khung menu 6 px bao tiêu đề, mục điều hướng và avatar. Các điều khiển cỡ bàn, spinbox và combobox dùng viền focus san hô.
- Cả hai dùng chung `RaisedSurface`, `RaisedPanel`, `RaisedButton` và `RaisedDialog`. Qt cập nhật palette, bán kính, độ dày và padding theo theme đang hoạt động. Khi đổi theme lúc thẻ lật, thẻ chuyển tới mặt cuối với token hiện tại. Modal vẫn mở và Auto Solve tiếp tục chạy khi đổi theme giữa ván.
- Bảng geometry, màu và cách thêm widget nằm trong [README GUI](../src/gui/README.md#tactile-editorial-theme). Lệnh chụp offscreen xuất ảnh xám Dark, trạng thái nút, focus, modal và 20 frame lật tất định.

### 6. Checklist trước Pull Request

- [x] Đối chiếu phạm vi cả `git diff --stat develop...HEAD` và working tree với `develop`: chỉ `src/gui/**`, `docs/tv4_vh_gui.md` và các thao tác xóa được phép (`main.py`, `requirements-dev.txt`, `tests/gui/**`).
- [x] `README.md` gốc và `requirements.txt` giống hệt local `develop`.
- [x] Không thêm file ghi chú, kế hoạch, báo cáo, test, script hay dependency mới; không có file untracked.
- [ ] Nạp và nghiệm thu toàn bộ mẫu TV5 tại `data/puzzles/3x3/`, `4x4/` theo [docs/context/puzzle_schema.md](context/puzzle_schema.md); dữ liệu và đặc tả đã có trong checkout.
- [x] App khởi động; smoke các màn hình chính và điều khiển chạy qua headless.
- [x] Công cụ capture chạy được; đủ ảnh 2× cho bàn bắt buộc, thẻ và highlight.
- [x] `docs/tv4_vh_gui.md` và `src/gui/README.md` đã cập nhật; code thừa trong các phần chạm tới đã lược bỏ.
- [ ] Hoàng gửi Dũng (TV5) xác nhận `PySide6>=6.6,<7`, nhờ thử cài trên máy Dũng; gửi Tuấn (TV3) interface `src/gui/core/backend.py` và thống nhất adapter Phase 2. Agent không gửi tin thay.
- [x] Hoàng kiểm tra tương tác desktop trên máy có display (Đã merge PR #5 vào `develop`).
