## Craw hoàn toàn nhất quán và dữ liệu thô
asdasdfSDfzskdgzsdgsdg
Đứng từ thư mục gốc dự án hoặc `Craw/` để chạy:
Tạo môi trưởng ảo và chạy để tải thư viện cần
`pip install -r ./requirements.txt` 
### A. Chạy chế độ Pilot (Thử nghiệm nhanh 5 mã tiêu biểu 2020–2025):
```bash
python chay_crawler.py --mode pilot
```
*Tốc độ: ~1.5 giây nếu đã có cache, hoặc ~5 giây nếu tải mới.*

### B. Chạy chế độ Full (Toàn bộ 111 mã cổ phiếu và 2 chỉ số 2016–2025):
```bash
python chay_crawler.py --mode full
```

### C. Bắt buộc tải mới từ API (Bỏ qua bộ đệm cache thô):
```bash
python chay_crawler.py --mode full --force
```

### D. Cào riêng một số mã cổ phiếu chỉ định:
```bash
python chay_crawler.py --tickers FPT HPG VCB MWG
```

### E. Tùy chọn: Đồng bộ bản sao dữ liệu ra thư mục gốc dự án:
Nếu bạn muốn sao chép toàn bộ dữ liệu vừa cào sang `data/raw/` của thư mục gốc:
```bash
python chay_crawler.py --mode full --export-to-root
```

---

## KIỂM THỬ ĐỘC LẬP (OFFLINE TESTS)

Bộ công cụ đi kèm 7 ca kiểm thử tự động, chạy offline hoàn toàn:
```bash
PYTHONPATH=Craw pytest -q Craw/tests/test_crawler.py
```
Kết quả mong đợi: `7 passed in 0.76s`.
