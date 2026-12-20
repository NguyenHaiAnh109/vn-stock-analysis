# Phân công đồ án phân tích cổ phiếu HOSE–HNX (2016–2025)

| STT | Họ và tên         | MSSV         | Phần phụ trách                           | Phần trăm đóng góp |
| --- | ----------------- | ------------ | ---------------------------------------- | ------------------ |
| 1   | Nguyễn Hải Anh    | 24110121     | Dữ liệu, bảng kết quả và tổng quan dự án |                    |
| 2   | Đặng Thanh Hòa    | 24110161     | Lợi suất, biến động và mức phân hóa      |                    |
| 3   | Nguyễn Quang Hùng | 24110166     | Đóng góp rủi ro và biểu đồ               |                    |
| 4   | Huỳnh Thế Khải    | 24110179<br> | Tích hợp, kiểm chứng và bàn giao         |                    |

## 1. Nguyễn Hải Anh — Dữ liệu, bảng kết quả, tổng quan dự án

- Chốt nguồn giá SSI, hồ sơ và ngành ICB từ VNDIRECT, dữ liệu chỉ số dùng để đối chiếu lịch phiên và bảng lịch sử niêm yết. Ghi rõ khoảng thời gian, quy ước giá và các trường hợp chưa xác minh được sàn.
- Phụ trách `nap.py`, `lam_sach.py`, `test_nap.py` và `test_lam_sach.py`. Bàn giao bảng sạch theo khóa `ma`, `ngay`, kèm thống kê trước và sau làm sạch.
- Hoàn thành tổng quan README.md giới thiệu và hướng dẫn dự án
- Làm báo cáo phần mình và bàn giao cho Khải
- Phụ Khải tổng hợp báo cáo và slide.

## 2. Đặng Thanh Hòa — Lợi suất, biến động và mức phân hóa

- Tính lợi suất và biến động theo mã–năm. Tổng hợp trung vị và số mã hợp lệ theo ngành–sàn–năm cho B1.
- Tính hai mức chênh lệch biến động cho B2, gồm chênh lệch giữa hai sàn trong cùng ngành và giữa các ngành trong cùng sàn. Chỉ so sánh các ngành đủ mẫu ở cả hai sàn.
- Bàn giao phần tính B1–B2 trong `phan_tich.py`, `test_phan_tich.py`, crawl dữ liệu history đi vào data/external và đoạn diễn giải hai vế đầu của câu hỏi nghiên cứu.
- Làm báo cáo phần mình và bàn giao cho Khải

## 3. Nguyễn Quang Hùng — Đóng góp rủi ro và biểu đồ

- Tính đóng góp phương sai của từng ngành trong danh mục mẫu trọng số bằng nhau cho B3. Kiểm tra tổng đóng góp xấp xỉ 100% khi phương sai dương, xử lý trường hợp phương sai bằng 0 và giữ các đóng góp âm nếu có.
- Phụ trách phần tính rủi ro trong `phan_tich.py`, `test_rui_ro.py`, `bieu_do.py` và `test_bieu_do.py`. Vẽ ba hình từ các bảng B1–B3 đã chốt.
- Bàn giao kết quả B3, ba PNG và chú thích diễn giải.
- Làm báo cáo phần mình và bàn giao cho Khải 

## 4. Huỳnh Thế Khải — Tích hợp, kiểm chứng và bàn giao

- Tích hợp các bước `nap`, `lam-sach`, `phan-tich`, `bieu-do` và `tat-ca` trong `chay.py`. Phối hợp để `__init__.py` xuất đủ sáu hàm công khai theo đề.
- Hoàn thiện README, `nhat_ky.log` và `tom_tat.json`. Chạy thử toàn bộ quy trình offline từ môi trường mới, máy khác, kiểm tra dữ liệu gốc (data raw) được giữ nguyên.
- Rà số lượng và phạm vi kiểm thử theo đề.
- kiểm tra câu hỏi của nhóm xem đã đầy đủ ý chưa, kiểm tra logic và sửa logic cho chặt `nap.py`, `lam_sach.py`.
- Ghép báo cáo và slide từ nội dung các thành viên bàn giao, đối chiếu số liệu với kết quả chạy và chuẩn bị lệnh demo.