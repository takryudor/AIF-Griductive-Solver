"""Vietnamese interface copy, keyed by the English Strings vocabulary."""

TEXT = {
    "loaded": "Đã mở", "auto_started": "Bắt đầu giải tự động.", "auto_paused": "Đã tạm dừng giải tự động.",
    "verdict_attempt": "Đưa ra kết luận",
    "appearance": "Diện mạo", "stats": "Thống kê điều tra",
    "moves": "Lượt", "rejected": "Bị bác", "hints": "Gợi ý",
    "left_region": "Vùng trái", "right_region": "Vùng phải",
    "no_clues": "CHƯA CÓ MANH MỐI", "next_deduction": "BƯỚC SUY LUẬN TIẾP THEO",
    "uncover": "Chọn một thẻ úp để chứng minh thân phận và mở manh mối.",
    "inspect": "Chọn manh mối để xem vùng liên quan hoặc nhấn Ctrl+H để nhận gợi ý.",
    "support": "Căn cứ",
    "tagline": "Mỗi kết luận đều cần có căn cứ.",
    "phase": "GIAI ĐOẠN 2 · ĐIỀU TRA BẰNG SUY LUẬN",
    "play": "Chơi", "continue_game": "Tiếp tục", "load": "Mở",
    "load_puzzle": "Mở câu đố…", "load_file": "Mở từ tệp…",
    "watch_auto": "Xem giải tự động", "how_to": "Hướng dẫn chơi",
    "settings": "Cài đặt", "about": "Giới thiệu", "quit": "Thoát",
    "back": "Quay lại", "menu": "Trình đơn", "resume": "Tiếp tục chơi",
    "restart": "Chơi lại", "hint": "Gợi ý", "auto_solve": "Giải tự động",
    "pause": "Tạm dừng", "step": "Giải một bước", "elapsed_time": "Thời gian đã chơi",
    "solved_cards": "Số thẻ đã giải", "thinking": "Đang suy luận…",
    "solved": "Đã giải {count}/{total}", "counters": "Lượt {moves} · Bị bác {rejected} · Gợi ý {hints}",
    "investigation": "Bảng điều tra", "clues": "Manh mối đã mở",
    "clue_help": "Chọn một manh mối để xem các ô liên quan. Chọn lại để bỏ đánh dấu.",
    "trace": "Nhật ký suy luận", "copy": "Sao chép", "export": "Xuất",
    "export_trace": "Xuất nhật ký", "screenshot": "Lưu ảnh màn hình",
    "pause_title": "Đã tạm dừng điều tra", "new_puzzle": "Ván mới",
    "change_size": "Đổi kích thước bàn", "main_menu": "Trình đơn chính",
    "cancel": "Hủy", "confirm": "Xác nhận", "criminal": "Tội phạm",
    "innocent": "Vô tội", "unknown": "Chưa rõ", "criminal_badge": "! [TỘI PHẠM]",
    "innocent_badge": "✓ [VÔ TỘI]", "hidden_badge": "? [CHƯA MỞ]",
    "highlight_clue": "Đánh dấu vùng manh mối", "clue_hidden": "Manh mối chưa mở",
    "confirm_verdict": "Xác nhận kết luận “{verdict}”?", "no_clue": "Chưa có manh mối công khai.",
    "puzzle_select": "Chọn vụ án", "custom_game": "Tùy chỉnh ván chơi", "grid_size": "Kích thước bàn",
    "difficulty": "Độ khó", "seed": "Mã tạo bàn", "random": "Ngẫu nhiên", "start": "Bắt đầu điều tra",
    "easy": "Dễ", "medium": "Trung bình", "hard": "Khó", "residents": "{count} cư dân · {size} × {size}",
    "revealed_count": "Mở sẵn {count} thẻ", "presentation": "Chế độ trình chiếu",
    "reload_faces": "Tải lại chân dung", "font_scale": "Cỡ chữ", "shortcuts": "Phím tắt",
    "file_menu": "Tệp", "game_menu": "Ván chơi", "view_menu": "Hiển thị", "help_menu": "Trợ giúp",
    "error": "Không thể hoàn tất thao tác", "keep_state": "Ván chơi hiện tại đã được giữ lại.",
    "timeout_message": "Bộ xử lý quá thời gian chờ. Trạng thái ván chơi trước đó đã được giữ lại.",
    "discard_title": "Rời vụ án này?", "discard_message": "Tiến trình của ván này sẽ bị mất.",
    "reset": "Khôi phục mặc định", "animation_speed": "Thời lượng hiệu ứng (250 ms = 1×)",
    "auto_delay": "Khoảng nghỉ giữa các bước giải", "reduced_motion": "Giảm chuyển động",
    "retro_effect": "Hiệu ứng cổ điển", "tooltips": "Hiện chú thích", "confirm_before": "Xác nhận trước khi kết luận",
    "presentation_default": "Khởi động ở chế độ trình chiếu", "default_size": "Kích thước bàn mặc định",
    "default_difficulty": "Độ khó mặc định", "theme": "Giao diện", "toggle_theme": "Đổi giao diện",
    "appearance_controls": "Hiển thị và điều khiển", "puzzle_defaults": "Thiết lập ván mới",
    "best_times": "Thành tích tốt nhất", "verdict_outcomes": "Kết quả suy luận",
    "light": "Sáng", "dark": "Tối", "system": "Hệ thống", "small": "Nhỏ", "normal": "Vừa", "large": "Lớn",
    "off": "Tắt", "fast": "Nhanh", "slow": "Chậm", "language": "Ngôn ngữ",
    "developer": "Nhà phát triển", "latency": "Độ trễ mô phỏng (ms)",
    "best_time": "Kỷ lục {size}×{size} · {time}", "no_record": "Chưa hoàn thành vụ án nào",
    "complete": "Đã phá án", "play_again": "Chơi lại", "summary": "Thời gian {time} · Lượt {moves} · Bị bác {rejected} · Gợi ý {hints}",
    "ready": "Hãy dùng các manh mối đã mở để chứng minh thân phận của một cư dân.",
    "accepted_explanation": "Đủ căn cứ để mở thẻ và công bố manh mối.",
    "not_provable_explanation": "Chưa đủ căn cứ để xác định thân phận.",
    "contradicted_explanation": "Manh mối chứng minh thân phận ngược lại.",
    "no_step": "Chưa thể chứng minh thêm ô nào.", "solved_message": "Đã xác định tất cả cư dân. Vụ án kết thúc.",
    "inconsistent_message": "Các manh mối đã mở mâu thuẫn với nhau. Hãy chơi lại hoặc mở vụ án khác.",
    "extra_size": "Bàn mở rộng {size}×{size} để thử hiệu năng.",
    "image_filter": "Ảnh PNG (*.png)", "puzzle_filter": "Câu đố JSON (*.json);;Mọi tệp (*)",
    "trace_filter": "Nhật ký văn bản (*.txt);;Nhật ký JSON (*.json)", "saved": "Đã lưu {path}",
    "version": "Phiên bản 1.0 · Giai đoạn 2", "team": "Nhóm thực hiện",
    "license": "Xây dựng bằng PySide6 (LGPL) và bộ giải SAT DPLL.",
    "help_text": """<h2>Suy luận để mở thẻ</h2><p>Mỗi cư dân là tội phạm hoặc người vô tội. Các manh mối đã mở đều đúng. Chỉ đưa ra kết luận khi bạn chứng minh được thân phận từ thông tin công khai.</p>
<h3>Các loại manh mối</h3><p><b>FACT</b> cho biết thân phận một ô. <b>SAME</b> và <b>DIFFERENT</b> cho biết hai ô cùng hay khác thân phận. <b>EXACTLY</b>, <b>AT_LEAST</b> và <b>AT_MOST</b> cho biết số tội phạm chính xác, ít nhất hoặc nhiều nhất trong một vùng. <b>PARITY</b> cho biết số đó chẵn hay lẻ. <b>COMPARE_COUNT</b> so sánh hai vùng. <b>COMPOUND</b> kết hợp các mệnh đề bằng phép toán logic.</p>
<p>Vùng có thể là một hàng, một cột, một nhóm ô hoặc các ô xung quanh một thẻ. Chọn manh mối để đánh dấu vùng liên quan.</p>
<h3>Mở thẻ</h3><p>Nhấp vào thẻ hoặc dùng phím mũi tên rồi nhấn Enter hay Space. Chọn Tội phạm (C) hoặc Vô tội (I). Khi mở thẻ, bạn sẽ thấy manh mối mới. Esc đóng hộp thoại, bỏ đánh dấu hoặc tạm dừng ván chơi.</p>""",
    "shortcuts_text": """Ctrl+O — Mở câu đố
Ctrl+R — Chơi lại
Ctrl+H — Gợi ý
Space — Giải một bước hoặc tạm dừng
Enter — Mở thẻ đang chọn
Phím mũi tên — Chọn thẻ
C / I — Kết luận tội phạm / vô tội
Esc — Đóng hộp thoại, bỏ đánh dấu hoặc tạm dừng
Ctrl+M — Trình đơn tạm dừng
Ctrl+Shift+S — Lưu ảnh màn hình ở kích thước 2×
Ctrl+Shift+R — Tải lại chân dung
F11 — Chế độ trình chiếu
F1 — Hướng dẫn chơi""",
}

PROFESSIONS = {
    "Architect": "Kiến trúc sư", "Artist": "Nghệ sĩ", "Baker": "Thợ làm bánh", "Banker": "Chủ ngân hàng",
    "Biologist": "Nhà sinh học", "Blacksmith": "Thợ rèn", "Botanist": "Nhà thực vật học",
    "Carpenter": "Thợ mộc", "Cartographer": "Nhà bản đồ học",
    "Ceramicist": "Nghệ nhân gốm", "Chef": "Đầu bếp", "Chemist": "Nhà hóa học", "Clockmaker": "Thợ chế tác đồng hồ",
    "Composer": "Nhạc sĩ sáng tác", "Cook": "Đầu bếp", "Courier": "Nhân viên chuyển phát",
    "Dancer": "Vũ công", "Dentist": "Nha sĩ", "Designer": "Nhà thiết kế", "Detective": "Thám tử",
    "Diplomat": "Nhà ngoại giao", "Doctor": "Bác sĩ", "Electrician": "Thợ điện", "Engineer": "Kỹ sư",
    "Farmer": "Nông dân", "Fisherman": "Ngư dân", "Florist": "Người bán hoa", "Gardener": "Người làm vườn",
    "Geologist": "Nhà địa chất", "Glassmaker": "Thợ thủy tinh", "Historian": "Nhà sử học", "Hunter": "Thợ săn",
    "Illustrator": "Họa sĩ minh họa", "Innkeeper": "Chủ quán trọ",
    "Jeweler": "Thợ kim hoàn", "Journalist": "Nhà báo", "Judge": "Thẩm phán", "Knight": "Hiệp sĩ",
    "Knitter": "Thợ đan len", "Lawyer": "Luật sư",
    "Librarian": "Thủ thư", "Locksmith": "Thợ khóa", "Mechanic": "Thợ cơ khí", "Merchant": "Thương nhân",
    "Meteorologist": "Nhà khí tượng", "Miner": "Thợ mỏ", "Musician": "Nhạc sĩ", "Navigator": "Hoa tiêu",
    "Nurse": "Điều dưỡng", "Optician": "Kỹ thuật viên kính mắt",
    "Painter": "Họa sĩ", "Paramedic": "Nhân viên cấp cứu", "Pharmacist": "Dược sĩ", "Photographer": "Nhiếp ảnh gia",
    "Pilot": "Phi công", "Plumber": "Thợ ống nước", "Potter": "Thợ gốm", "Programmer": "Lập trình viên",
    "Researcher": "Nhà nghiên cứu", "Sailor": "Thủy thủ", "Scholar": "Học giả", "Scientist": "Nhà khoa học",
    "Sculptor": "Nhà điêu khắc", "Seamster": "Thợ may", "Shipwright": "Thợ đóng tàu",
    "Shoemaker": "Thợ đóng giày", "Surveyor": "Kỹ sư trắc địa", "Tailor": "Thợ may", "Teacher": "Giáo viên",
    "Technician": "Kỹ thuật viên", "Translator": "Biên dịch viên", "Veterinarian": "Bác sĩ thú y",
    "Watchmaker": "Thợ đồng hồ", "Weaver": "Thợ dệt", "Woodworker": "Thợ chế tác gỗ",
    "Writer": "Nhà văn", "Zoologist": "Nhà động vật học", "Archivist": "Nhân viên lưu trữ", "Astronomer": "Nhà thiên văn",
}
