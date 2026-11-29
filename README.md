## Thu thập dữ liệu

Chạy từ thư mục gốc của dự án, sau khi cài `requirements.txt`. Mã thu thập nằm trong `thu_thap/` và dùng cấu hình ở `cau_hinh.yaml`.

```bash
python -m thu_thap --mode pilot
python -m thu_thap --mode full
python -m thu_thap --tickers FPT HPG VCB MWG
```

Thêm `--force` để tải lại vào `data/crawl_cache/`. Có thể dùng `--export-dir <thu-muc-moi>` để xuất bản sao sang một thư mục chưa tồn tại. Bản dữ liệu gốc trong `data/raw/` được đọc để chạy lại các kết quả.

### Kiểm thử crawler offline

```bash
python -m pytest -q tests/test_thu_thap.py
```
