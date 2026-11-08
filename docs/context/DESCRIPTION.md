# ĐỒ ÁN 2: BỘ GIẢI TRÒ CHƠI GRIDUCTIVE (GRIDUCTIVE SOLVER)

**Môn học:** CSC14003 – Cơ sở Trí tuệ nhân tạo  
**Khoa Công nghệ Thông tin – Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM**

---

## 1. Giới thiệu tổng quan

**Griductive** là một trò chơi suy luận dạng lưới. Trong trò chơi:

- Mỗi người trên bàn cờ bí mật mang một trong hai thân phận: **Tội phạm (Criminal)** hoặc **Vô tội (Innocent)**.
- Các phát biểu (manh mối - clues) được hiển thị công khai trên các thẻ bài mở luôn luôn **ĐÚNG**.
- Người chơi xác định từng nhân vật một thông qua các **phán đoán có thể chứng minh được (provable verdict)**.
- Khi đưa ra một phán đoán đúng và có cơ sở logic, thẻ bài của nhân vật đó sẽ được lật mở và hé lộ thêm một manh mối mới.
- **Quy tắc tối quan trọng:** Người chơi **TUYỆT ĐỐI KHÔNG ĐƯỢC ĐOÁN**. Một phán đoán chỉ được chấp nhận khi nó được suy diễn tất yếu theo logic từ thông tin hiện có.

**Mục tiêu đồ án:**  
Xây dựng một bộ giải Griductive tự động không đoán (no-guess solver) dựa trên:

1. **Logic mệnh đề (Propositional Logic)**.
2. **Mã hóa CNF (Conjunctive Normal Form Encoding)**.
3. **Bộ giải DPLL SAT Solver tự cài đặt**.

Hệ thống chỉ đưa ra các phán đoán được kéo theo về mặt logic, tuần tự mở các manh mối, đồng thời có khả năng phát hiện các trạng thái mơ hồ hoặc mâu thuẫn.

---

## 2. Luật chơi (Gameplay)

### 2.1 Bàn cờ và Manh mối

- **Kích thước lưới:** $N \times N$, thông thường $N \in \{3, 4, 5\}$.
- **Thành phần mỗi ô:** Chứa một nhân vật với trạng thái ẩn (**Criminal** hoặc **Innocent**) và kèm theo một manh mối có cấu trúc.
- **Tọa độ:**
  - Hàng được đánh số từ trên xuống dưới: $1, 2, \dots, N$.
  - Cột được ký hiệu bằng chữ cái từ trái sang phải: $A, B, C, \dots$ (Ví dụ: `C2` là ô tại cột C, hàng 2).
  - Tên nhân vật được xếp theo thứ tự bảng chữ cái theo tên hiển thị.
- **Trạng thái ban đầu:** Một số thẻ bài được lật ngửa ban đầu; trạng thái và manh mối của chúng tạo thành trạng thái cơ sở tri thức công khai ban đầu ($KB_0$). Các thẻ còn lại đều úp mặt.
- **Tính chất manh mối:** Mọi manh mối đã mở đều là **sự thật** (không phụ thuộc vào việc người sở hữu manh mối là Criminal hay Innocent — đây **không** phải là bài toán kẻ nói dối/người nói thật). Tên và nghề nghiệp không mang giá trị logic trừ khi manh mối đề cập trực tiếp.
- **Các vùng (Regions) bắt buộc hỗ trợ:**
  - **Hàng (Row):** Tất cả các ô có cùng số hàng.
  - **Cột (Column):** Tất cả các ô có cùng chữ cái cột.
  - **Láng giềng (Neighbors):** Các ô tiếp xúc ngang, dọc hoặc chéo (không tính chính ô đó). Ô nằm giữa có 8 láng giềng; ô ở cạnh và góc có ít hơn (5 hoặc 3 láng giềng).
  - **Vùng tường minh (Explicit region):** Một danh sách các ô cụ thể được chỉ định trong manh mối.
- **Định dạng:** Manh mối được cung cấp dưới dạng cấu trúc dữ liệu; GUI có thể hiển thị dưới dạng ngôn ngữ tự nhiên (không yêu cầu xử lý ngôn ngữ tự nhiên - NLP).

### 2.2 Vòng lặp suy luận (Deduction Loop)

Tại bước $t$, cơ sở tri thức $KB_t$ chỉ chứa các manh mối đã mở và các trạng thái đã được chứng minh trước đó:

1. **Chọn nhân vật:** Chọn một nhân vật chưa giải có trạng thái bị ép buộc theo logic bởi $KB_t$. Nếu có nhiều nhân vật thỏa mãn, chọn một cách tất định (deterministic), ví dụ theo thứ tự từ trên xuống dưới, từ trái sang phải (row-major).
2. **Gửi phán đoán:** Gửi `CRIMINAL` hoặc `INNOCENT`. Nếu phán đoán được kéo theo (entailed), lật thẻ bài, thêm trạng thái và manh mối mới vào để tạo thành $KB_{t+1}$.
3. **Trường hợp không suy diễn được:** Nếu không có trạng thái nào bị ép buộc, trả về `UNKNOWN`; không được đoán hay lật thẻ.
4. **Xử lý phán đoán bị từ chối:** Giữ nguyên trạng thái trò chơi. Giao diện báo:
   - `NOT_PROVABLE`: khi không có phán đoán nào bị ép buộc từ tri thức hiện tại.
   - `CONTRADICTED`: khi phán đoán đối lập mới là điều bắt buộc.

- **Tính hợp lệ:** Một câu đố chuẩn tắc có duy nhất một phép gán hoàn chỉnh trạng thái Criminal và Innocent.

---

## 3. Mô hình hóa Logic (Logical Formulation)

### 3.1 Biến mệnh đề

Với mỗi nhân vật $i$, định nghĩa một biến Boolean chính:
$$C_i = \begin{cases} \text{True}, & \text{nếu nhân vật } i \text{ là Criminal} \\ \text{False}, & \text{nếu nhân vật } i \text{ là Innocent} \end{cases}$$

- Bảng ánh xạ biến (variable map) phải có tính tất định.
- Có thể sử dụng các biến phụ trợ (auxiliary variables) khi mã hóa, nhưng phải tách biệt rõ ràng với các biến chính $C_i$.

### 3.2 Ngôn ngữ manh mối cốt lõi (Core Clue Language)

Hệ thống bắt buộc hỗ trợ 6 mẫu manh mối sau:

| Loại manh mối | Ý nghĩa                                            | Nội dung Logic                     |
| :------------ | :------------------------------------------------- | :--------------------------------- |
| `FACT`        | Một người có trạng thái xác định                   | Literal đơn: $C_i$ hoặc $\neg C_i$ |
| `SAME`        | Hai người có cùng trạng thái                       | $C_i \leftrightarrow C_j$          |
| `DIFFERENT`   | Hai người có trạng thái khác nhau                  | $C_i \oplus C_j$                   |
| `EXACTLY`     | Đúng $k$ người trong một vùng là Criminal          | $\sum_{i \in R} C_i = k$           |
| `AT_LEAST`    | Có ít nhất $k$ người trong một vùng là Criminal    | $\sum_{i \in R} C_i \ge k$         |
| `AT_MOST`     | Có nhiều nhất $k$ người trong một vùng là Criminal | $\sum_{i \in R} C_i \le k$         |

- Với các manh mối đếm số lượng: $k \in \mathbb{Z}$ thỏa $0 \le k \le |R|$. Từ khóa `NO` tương đương với `EXACTLY(0, region)`.
- **Phần mở rộng (Extensions):** Mỗi nhóm phải cài đặt **ít nhất 2 phần mở rộng khác biệt**, ví dụ:
  - Ràng buộc chẵn lẻ (parity constraint).
  - So sánh số lượng tội phạm giữa 2 vùng (comparison between regional counts).
  - Ràng buộc liên thông (connectivity constraint).
  - Manh mối phức hợp (compound clue).
  - Biểu thức vùng nâng cao (vùng giao nhau, láng giềng chung, ô biên, các góc, các ô nằm giữa 2 nhân vật).

### 3.3 Cơ sở tri thức CNF (CNF Knowledge Base)

- **Cấm viết sẵn công thức CNF bằng tay** cho từng câu đố. Mọi manh mối mở phải được tự động chuyển đổi thành dạng chuẩn hội (CNF).
- Các phán đoán đã biết được biểu diễn dưới dạng các mệnh đề đơn (unit clauses).
- Sinh viên có thể chọn bất kỳ phương pháp mã hóa ràng buộc số lượng (cardinality encoding) chính xác nào (chấp nhận mã hóa tổ hợp trực tiếp do vùng kích thước nhỏ $\le 8$ ô).
- Chương trình phải thống kê và báo cáo: số biến chính, số biến phụ trợ, và số mệnh đề CNF được sinh ra cho mỗi câu đố.

### 3.4 Mô hình và Logic Kéo theo (Model vs. Logical Consequence)

Một lời giải thỏa mãn (satisfying model) chỉ là một phép gán khả dĩ. Một phán đoán chỉ hợp lệ khi nó đúng trong **mọi** mô hình của KB hiện tại:

- $KB_t \models C_i \iff KB_t \land \neg C_i \text{ là UNSAT}$
- $KB_t \models \neg C_i \iff KB_t \land C_i \text{ là UNSAT}$

**Quy tắc kết luận cho nhân vật $i$ tại bước $t$:**

- Trả về `CRIMINAL` nếu $KB_t \land \neg C_i$ là **UNSAT**.
- Trả về `INNOCENT` nếu $KB_t \land C_i$ là **UNSAT**.
- Trả về `UNKNOWN` nếu cả hai công thức $KB_t \land \neg C_i$ và $KB_t \land C_i$ đều **SAT**.
- Trả về `INCONSISTENT` nếu bản thân $KB_t$ là **UNSAT**.

---

## 4. Yêu cầu chi tiết và Thang điểm

### Yêu cầu chung:

- Ngôn ngữ lập trình: **Python**.
- Được dùng thư viện hỗ trợ GUI hoặc cấu trúc dữ liệu cơ bản.
- **Phải tự cài đặt các thuật toán cốt lõi** (không dùng các thư viện SAT solver bên ngoài như `pysat`, `z3`, `scipy`,...).
- Cấu trúc mã nguồn rõ ràng, chuyên nghiệp.

---

### 4.1 Tái hiện Trò chơi có Giao diện đồ họa - Reimplement the Game (10 điểm)

Phần mềm **bắt buộc phải có GUI** (ứng dụng desktop hoặc web):

- Hiển thị lưới bàn cờ, tọa độ hàng/cột, tên nhân vật, nghề nghiệp, trạng thái đã biết, các thẻ mở và thẻ úp.
- Cho phép người chơi gọi một nhân vật là `CRIMINAL` hoặc `INNOCENT`.
- Khi phán đoán đúng và có căn cứ: chấp nhận phán đoán, đánh dấu trạng thái nhân vật và lật thẻ để hé lộ manh mối mới.
- Từ chối phán đoán chưa đủ căn cứ mà **không làm lộ** manh mối ẩn. Phân biệt rõ:
  - `NOT_PROVABLE`: cả hai trường hợp đều chưa bị ép buộc.
  - `CONTRADICTED`: trường hợp ngược lại mới là đúng logic.
- Khi bấm chọn một manh mối đã mở: tự động **highlight (làm nổi bật)** trực quan các ô/nhân vật liên quan hoặc được đếm bởi manh mối đó.
- Cung cấp các nút điều khiển:
  - `Load`: Nạp câu đố.
  - `Restart`: Chơi lại từ đầu.
  - `Hint`: Gợi ý manh mối liên quan và/hoặc nhân vật có thể chứng minh tiếp theo.
  - `Auto Solve`: Tự động giải toàn bộ bàn cờ từng bước.
- **Tách biệt kiến trúc rõ ràng:**
  - `Game Engine`: Nắm toàn bộ dữ liệu bàn cờ, đáp án ẩn và các manh mối chưa mở.
  - `Logic Agent`: Chỉ được nhận tri thức công khai (manh mối đã mở và phán đoán đã chứng minh), tuyệt đối không được đọc dữ liệu ẩn.

---

### 4.2 Biểu diễn Logic tự động & Mã hóa CNF (10 điểm)

Xây dựng một bộ mã hóa (encoder) tái sử dụng được:

- Ánh xạ tất định giữa nhân vật và biến mệnh đề.
- Kiểm tra tính hợp lệ của tham số manh mối và các vùng tham chiếu.
- Chuyển đổi toàn bộ các mẫu manh mối (core & extensions) sang CNF.
- Thêm các phán đoán đã biết dưới dạng unit clauses.
- Xây dựng cơ sở tri thức tại bước $t$:
  $$KB_t = \text{CNF}(\text{revealed clues}) \land \bigwedge \text{unit clauses for proved verdicts}$$
  (Tuyệt đối không chứa trạng thái ẩn và manh mối chưa mở).
- Báo cáo số lượng biến chính, biến phụ trợ và số mệnh đề tạo ra.
- **Direct Semantic Evaluator:** Cài đặt ít nhất một hàm đánh giá ngữ nghĩa trực tiếp cho từng mẫu manh mối cốt lõi (kiểm tra tính đúng/sai của manh mối đối với một phép gán hoàn chỉnh mà không cần gọi bộ mã hóa CNF).

---

### 4.3 Bộ giải DPLL SAT Solver tự viết (10 điểm)

Cài đặt thuật toán Davis-Putnam-Logemann-Loveland (DPLL) với các yêu cầu tối thiểu:

1. **Lan truyền đơn vị (Unit propagation)**.
2. **Phát hiện xung đột (Conflict detection)**.
3. **Chọn biến tất định (Deterministic variable selection)**.
4. **Nhánh đệ quy và quay lui (Recursive branching and backtracking)**.
5. **Trả về kết quả:** `SAT` (kèm phép gán hoàn chỉnh) hoặc `UNSAT`.
6. **Thu thập số liệu đo lường:** Số lần ra quyết định (decisions), số lần lan truyền (propagations), số lần quay lui (backtracks) và thời gian thực thi (runtime).
   _(Khử biến đơn thuần - Pure-literal elimination và các heuristic phân nhánh nâng cao là tùy chọn bổ sung)._

---

### 4.4 Deductive Logic Agent (20 điểm)

Xây dựng agent tự động dựa trên DPLL solver:

- Phân loại mọi nhân vật chưa giải thành: `CRIMINAL`, `INNOCENT`, hoặc `UNKNOWN`.
- Chỉ chọn phán đoán bị ép buộc theo logic, **TUYỆT ĐỐI KHÔNG ĐOÁN**.
- Yêu cầu `GameEngine` trả về manh mối tương ứng sau khi phán đoán được chấp nhận.
- Cập nhật KB và lặp lại cho đến khi giải xong hoặc rơi vào trạng thái dừng.
- Xuất vết suy luận (**deduction trace**) gồm: số bước, mã định danh các manh mối đang kích hoạt, các câu truy vấn SAT thực hiện, phán đoán đưa ra, và manh mối mới mở.
- Cung cấp tính năng kiểm tra tính nghiệm duy nhất (**uniqueness check**) riêng biệt cho toàn bộ tập manh mối.
- Tính năng `Hint` xác định một nhân vật hiện đang bị ép buộc (không được đọc lời giải ẩn).

---

### 4.5 Thực nghiệm - Experiments (10 điểm)

Đánh giá hệ thống trên nhiều câu đố kích thước $3 \times 3$ và $4 \times 4$. Có thể bổ sung câu đố $5 \times 5$ để kiểm thử ứng suất (stress case).

Với mỗi trường hợp kiểm thử, ghi nhận đầy đủ:

1. Số biến chính và biến phụ.
2. Số mệnh đề CNF.
3. Số lượt gọi bộ giải SAT (SAT calls).
4. Số decisions, propagations và backtracks.
5. Số bước suy luận (deduction steps) hoặc số đợt mở thẻ (reveal waves).
6. Thời gian chạy (Runtime).

_Lưu ý:_ Phải dùng cùng một bộ puzzle để đối chiếu. Báo cáo trung thực các trường hợp thất bại/timeout, không tự ý loại bỏ khỏi kết quả.

---

### 4.6 Báo cáo - Report (30 điểm)

Nộp báo cáo định dạng PDF chỉn chu gồm các mục:

1. **Kế hoạch & Phân công công việc (Project Planning & Task Distribution):**
   - Trách nhiệm của từng thành viên, các task được giao và tỷ lệ phần trăm hoàn thành.
   - Điểm cá nhân = Điểm nhóm $\times$ % hoàn thành.
2. **Mô hình hóa bài toán (Problem Formulation):** Biến mệnh đề, ngữ nghĩa manh mối, cơ sở tri thức KB và giao thức mở thẻ.
3. **Mã hóa CNF (CNF Encoding):** Trình bày dẫn xuất toán học chi tiết cho ít nhất 1 manh mối nhị phân và 1 manh mối đếm số lượng.
4. **Thuật toán (Algorithms):** DPLL, phân loại kéo theo (entailment), kiểm tra nghiệm duy nhất (uniqueness check), và vòng lặp suy luận.
5. **Thực nghiệm (Experiments):** Bảng số liệu biểu đồ, quan sát/nhận xét, phân tích các trường hợp thất bại và hạn chế của hệ thống.
6. **Tài liệu tham khảo & Phụ lục (References & Appendix):** Danh mục tài liệu tham khảo và phụ lục mô tả việc sử dụng Generative AI (các prompt đã dùng).

---

### 4.7 Video Thuyết minh - Demonstration Video (10 điểm)

- Thời lượng: **5 đến 10 phút**.
- Đăng tải lên **Google Drive** và bật quyền truy cập công khai cho bất kỳ ai có link (kiểm tra lại bằng tab ẩn danh). **KHÔNG nộp link YouTube**.
- Nội dung video:
  - **Demo giao diện đồ họa (5 điểm):** Giới thiệu các thành phần trên GUI.
  - **Demo tính năng (5 điểm):**
    - Chơi thủ công (thao tác người dùng phán đoán, bắt lỗi `NOT_PROVABLE`, `CONTRADICTED`, highlight vùng,...).
    - Chạy bộ giải tự động (chọn màn chơi, chạy solver, hiển thị kết quả và quá trình suy luận).
- Thuyết minh hoặc phụ đề rõ ràng bằng tiếng Việt hoặc tiếng Anh.

---

## 5. Quy định Nộp bài

- **Định dạng file:** File nén `.zip` hoặc `.rar`, đặt tên theo định dạng `StudentID1_StudentID2_...`
- Nếu file nén lớn hơn 20MB: upload lên Google Drive và nộp link.
- **Cấu trúc thư mục nộp bài chuẩn:**
  ```text
  StudentID1_StudentID2_.../
  ├── Source/
  │   ├── main.py
  │   ├── README.md              # Hướng dẫn chi tiết cách cài đặt và chạy mã nguồn
  │   ├── requirements.txt       # Danh sách thư viện cần cài đặt
  │   └── ...                    # Các module mã nguồn khác
  └── Report.pdf                 # Báo cáo PDF (chứa sẵn URL xem Video demo)
  ```

---

## 6. Lưu ý quan trọng

- Đây là bài tập theo **NHÓM**.
- Thời gian thực hiện: khoảng **3 tuần**.
- **Quy định về AI:** Không cấm sử dụng các công cụ Generative AI, nhưng phải sử dụng có hiểu biết và minh bạch. Giảng viên/trợ giảng có quyền phỏng vấn vấn đáp ngẫu nhiên các nhóm để đánh giá kiến thức thực tế.
- Mọi hành vi gian lận hoặc sao chép mã nguồn (đạo văn) sẽ bị xử lý nhận điểm 0 cho toàn bộ môn học.
