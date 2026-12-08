# Ngữ cảnh làm việc của dự án

- Trao đổi bằng tiếng Việt. Khi người dùng nhắc `/cd C:\Users\admin\vn-stock-analysis` hoặc quay lại dự án này, dùng ghi chú bên dưới để nối tiếp công việc. Cập nhật ghi chú khi người dùng chốt thay đổi về phạm vi, phân công hoặc trạng thái công việc.

## Ghi chú từ cuộc trao đổi ngày 2026-12-07

- Người dùng phụ trách **thành viên 3**. Phạm vi gồm tính đóng góp phương sai theo ngành (B3), vẽ ba biểu đồ từ B1–B3 đã chốt, kiểm thử phần rủi ro và biểu đồ, bàn giao B3, ba PNG và chú thích diễn giải.
- **Thành viên 4** phụ trách viết điểm chạy tích hợp. Các phần hiện chạy riêng. Tệp `chay.py` đang trống theo phân công ở thời điểm rà soát.
- `BoRuiRo.tinh()` trong `src/vn_stock_analysis/phan_tich.py` tạo B3. `ve_tat_ca_bieu_do()` trong `src/vn_stock_analysis/bieu_do.py` nhận B1–B3 và xuất ba PNG. Khi tích hợp, thống nhất với thành viên 4 về tên hàm, đầu vào và đầu ra.
- Tại thời điểm rà soát, 18 kiểm thử rủi ro đều đạt. Các việc còn mở gồm cập nhật `tests/test_bieu_do.py` theo API hiện tại, kiểm tra tính nhất quán giữa `phien` và `ngay` trong `BoRuiRo`, xử lý Hình 3 khi phương sai bằng 0, và đối chiếu PNG cùng chú thích với bảng Leader chốt. B2 lúc rà soát có 4 năm ngành mạnh hơn và 6 năm sàn mạnh hơn, khác chú thích cũ.
- Cuộc trao đổi trước đó chỉ rà soát. Hãy đối chiếu lại với trạng thái repo mới nhất trước khi kết luận lỗi nào còn tồn tại.

## Cập nhật ngày 2026-12-08

- Đã khôi phục `ve_bieu_do(df, thu_muc_ra)` cho bảng giá sạch có nhãn sàn đã xác minh và giữ `ve_tat_ca_bieu_do(b1, b2, b3, thu_muc_ra)` cho luồng đã tính sẵn các bảng.
- Đã cập nhật kiểm thử biểu đồ, đánh dấu dữ liệu thiếu ở Hình 2, xuất ảnh thông báo nếu B3 có phương sai bằng 0 và tạo lại ba PNG theo tên đang được Git theo dõi. Chú thích Hình 2 đã đồng bộ với B2.
- B3 dùng các cặp phiên HOSE/HNX đã xác minh từ lịch sử niêm yết qua `BoRuiRo.tinh_theo_san_xac_minh()`. Tài chính đứng đầu với 39,45% đóng góp phương sai và 35,24% tỷ trọng bình quân. Hình 3 và chú thích đã đồng bộ. HBC vẫn thuộc `UNCLASSIFIED` theo dữ liệu hiện có.
- Ba PNG trong `ket_qua/bieu_do/` đã được tạo lại từ B1–B3 đã chốt và đối chiếu với chú thích. Ảnh demo nằm trong `ket_qua/bieu_do_demo/`. Kiểm tra đối chiếu `phien`–`ngay` là mục riêng còn mở. `chay.py` thuộc thành viên 4.
