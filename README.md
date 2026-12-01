## Thu thập dữ liệu

Từ thư mục gốc của dự án, sau khi cài `requirements.txt`, chạy:

```bash
python -m craw_du_lieu --export-dir data/raw_new
```

```bash
python -m craw_du_lieu --mode raw # neu chua co se chay, neu co roi se bao la da ton tai
```

Lệnh này tạo `data/raw/` lần đầu sau khi đã thu thập đủ dữ liệu. Nếu thư mục đã tồn tại, crawler báo lỗi và giữ nguyên các tệp hiện có. Danh sách mã và khoảng ngày 2016–2025 nằm trong `cau_hinh.yaml`. Kết quả giữ cấu trúc nguồn và tên tệp, ví dụ `source_a_stock_price/FPT.json`. Chương trình phân tích chỉ đọc bộ dữ liệu đã chốt trong `data/raw/`.

Dùng `python -m craw_du_lieu --export-dir data/raw_moi` khi cần xuất ra một thư mục mới khác để đối chiếu.

Crawler đọc lại những phần đã tải thành công từ `data/crawl_cache/` và gọi API cho những phần còn thiếu. Nếu lần thu thập chưa đủ dữ liệu, xem lỗi trong `data/crawl_cache/crawl_summary.json` rồi chạy lại cùng lệnh để tiếp tục. Để tải mới từ đầu, có thể đổi `crawl_cache` và `summary_json` sang một vị trí mới trong cấu hình.

### Kiểm thử crawler offline

```bash
python -m pytest -q tests/test_thu_thap.py
```
