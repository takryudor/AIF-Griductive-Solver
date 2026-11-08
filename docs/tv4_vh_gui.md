# TV4 — Võ Nguyễn Việt Hoàng (24120249) | GUI & Media Lead

- **Git Branch:** `feature/gui-app`
- **Vai trò tổng quát:** Kỹ sư Giao diện đồ họa (GUI/UX) & Chủ trì sản xuất Video Thuyết minh (10% tổng điểm).
- **Trách nhiệm xuyên suốt đồ án:**
  - **Code:** Thiết kế và cài đặt ứng dụng Desktop GUI trực quan bằng Python (`Tkinter` hoặc `CustomTkinter` / `PyQt`), hỗ trợ chơi thủ công, hiển thị lỗi phán đoán (`NOT_PROVABLE`, `CONTRADICTED`), highlight vùng manh mối, nút `Hint` và hoạt ảnh `Auto Solve`.
  - **Video & Báo cáo:** Chủ trì quay, thuyết minh/phụ đề và dựng Video Demo (5–10 phút, upload Google Drive công khai); chụp ảnh giao diện chất lượng cao cho báo cáo LaTeX.

---

<!-- ====================================================================== -->
<!-- CẬP NHẬT PHASE MỚI Ở NGAY BÊN DƯỚI DÒNG NÀY (TOP-DOWN)                -->
<!-- Khi sang Phase mới, thêm `---` và `## Phase X` ở phía trên Phase cũ    -->
<!-- Không xóa comment này                                                  -->
<!-- ====================================================================== -->

## Phase 1: Thiết kế Layout & Xây dựng Khung Giao diện Cơ bản (Mock UI)

- **Deadline:** **Thứ Bảy, 14/11/2026 — 23:59** _(Chốt tiến độ T7 hàng tuần)_
- **Mục tiêu Phase 1:** Lên bản phác thảo bố cục (_wireframe_) và cài đặt thành công cửa sổ ứng dụng chạy được độc lập (`python -m src.gui.app`), hiển thị đẹp mắt bàn cờ lưới $N \times N$ ($3\times3, 4\times4, 5\times5$), bảng danh sách manh mối và cụm nút điều khiển sẵn sàng để kết nối vào `GameEngine` & `LogicAgent` ở Phase 2.

### 1. Các file liên quan trong Phase 1

- `src/gui/app.py` — Lớp `GriductiveApp` dựng giao diện hoàn chỉnh phần hiển thị và dữ liệu giả lập (mock data) để test UX.
- _(Nếu dùng thư viện ngoài như `customtkinter` hoặc `PyQt6`, báo TV5 cập nhật vào `requirements.txt`. Khuyến nghị dùng `Tkinter` / `CustomTkinter` vì nhẹ và dễ đóng gói nhất)._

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

- [ ] Chọn thư viện GUI (`Tkinter` chuẩn hoặc `CustomTkinter` / `PyQt6`) và thống nhất với nhóm (Ngày 1–2).
- [ ] Nhắc TV5 gửi file puzzle JSON mẫu và chốt interface hàm gọi với TV3.
- [ ] Thiết kế và vẽ được lưới bàn cờ động thích ứng với cả $N=3, 4, 5$, đầy đủ nhãn cột (`A, B, ...`) và nhãn hàng (`1, 2, ...`).
- [ ] Hiển thị thẻ bài đầy đủ 3 trạng thái: Úp mặt, Criminal, Innocent (kèm tên, nghề nghiệp, tọa độ).
- [ ] Dựng khu vực danh sách manh mối công khai; cài đặt hàm `highlight_cells(coords)` khi click vào manh mối.
- [ ] Dựng đầy đủ các nút bấm điều khiển (`Load`, `Restart`, `Hint`, `Auto Solve`) và khung hiển thị thông báo (`NOT_PROVABLE`, `CONTRADICTED`, `SOLVED`).
- [ ] Chạy thử `python -m src.gui.app` với dữ liệu mock $3\times3$ và $4\times4$ chạy mượt mà, không bị lỗi giao diện.
- [ ] Tạo Pull Request từ `feature/gui-app` vào `develop` trước **23:59 Thứ Bảy, 14/11/2026**.
