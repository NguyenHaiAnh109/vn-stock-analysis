# Cấu trúc thư mục đồ án HOSE–HNX

Cây dưới đây mô tả các tệp phục vụ đồ án và vai trò của chúng. Các mục ghi **[khung trống]** đã có tệp để nhóm tự triển khai. Các đầu ra **[sinh khi chạy]** chỉ xuất hiện hoặc có nội dung sau khi chương trình tương ứng chạy.

```text
vn-stock-analysis/
├── README.md                         # Hướng dẫn chạy crawler và kiểm thử crawler
├── README_CAU_TRUC.md                # Cây thư mục và chức năng từng tệp
├── PHAN_CONG.md                      # MSSV, họ tên, phần phụ trách, số commit [khung trống]
├── requirements.txt                  # Danh sách thư viện Python cần cài
├── cau_hinh.yaml                     # Mã cổ phiếu, khoảng ngày, API và đường dẫn của crawler
├── chay.py                           # Điểm vào pipeline phân tích đồ án [khung trống]
├── .gitignore                        # Quy tắc loại tệp khỏi Git [khung trống]
│
├── thu_thap/                         # Crawler độc lập, chạy từ thư mục gốc
│   ├── __init__.py                   # Khai báo các lớp crawler có thể nhập từ gói
│   ├── __main__.py                   # Đọc tùy chọn và điều phối thu thập, lưu báo cáo, xuất bản sao
│   ├── config.py                     # Đọc cấu hình YAML dành cho crawler
│   ├── data_source.py                # Lớp nguồn chung, gửi yêu cầu API, thử lại và lưu JSON
│   ├── exceptions.py                 # Các loại lỗi riêng của crawler
│   ├── chart_cache.py                # Bộ đệm theo mã và khoảng ngày, kiểm tra phản hồi giá
│   ├── stock_price_crawler.py        # Thu thập lịch sử giá cổ phiếu từ SSI
│   ├── market_index_crawler.py       # Thu thập chuỗi chỉ số VNINDEX và HNXINDEX từ SSI
│   └── company_profile_crawler.py    # Thu thập hồ sơ doanh nghiệp và ngành ICB từ VNDIRECT
│
├── data/
│   ├── raw/                          # Dữ liệu gốc dùng để tái lập, chỉ đọc khi phân tích
│   │   ├── source_a_stock_price/     # JSON giá cổ phiếu SSI theo mã
│   │   ├── source_b_company_profile/ # JSON hồ sơ doanh nghiệp và phân ngành ICB
│   │   └── source_c_market_index/    # JSON chỉ số thị trường
│   ├── external/                     # Bảng tra bổ sung, ví dụ lịch sử niêm yết theo sàn
│   ├── interim/                      # Dữ liệu ghép hoặc chuẩn hóa trung gian
│   ├── processed/                    # Dữ liệu sạch dùng để phân tích
│   └── crawl_summary.json            # Báo cáo có sẵn từ lần thu thập trước
│
├── src/
│   └── vn_stock_analysis/            # Gói phân tích chính của đồ án
│       ├── __init__.py               # Xuất sáu hàm công khai theo đề [khung trống]
│       ├── cau_hinh.py               # Đọc và kiểm tra cấu hình phân tích [khung trống]
│       ├── lop_co_so.py              # Lớp cơ sở, giao diện chung và ngoại lệ [khung trống]
│       ├── nap.py                    # Đọc và ghép giá, hồ sơ, ngành theo khóa [khung trống]
│       ├── lam_sach.py               # Xử lý khuyết tật, thống kê trước và sau [khung trống]
│       ├── phan_tich.py              # Tính lợi suất, biến động, phân hóa và rủi ro [khung trống]
│       └── bieu_do.py                # Tạo biểu đồ từ kết quả tính toán [khung trống]
│
├── tests/
│   ├── du_lieu_mau/                  # Dữ liệu nhỏ cho kiểm thử offline
│   ├── test_thu_thap.py              # Kiểm thử API mô phỏng, bộ đệm, xuất và báo lỗi của crawler
│   ├── test_nap.py                   # Kiểm thử nạp và ghép dữ liệu [khung trống]
│   ├── test_lam_sach.py              # Kiểm thử làm sạch và đối chiếu số đếm [khung trống]
│   ├── test_phan_tich.py             # Kiểm thử công thức và câu trả lời [khung trống]
│   └── test_bieu_do.py               # Kiểm thử tạo hình và vị trí lưu [khung trống]
│
├── notebooks/
│   └── 1.0-khao-sat-ban-dau.ipynb     # Khảo sát dữ liệu và thử cách phân tích [khung trống]
│
├── ket_qua/
│   ├── hinh/                         # Biểu đồ PNG [sinh khi chạy]
│   ├── bang/                         # Các bảng kết quả CSV [sinh khi chạy]
│   ├── tom_tat.json                  # Số liệu trả lời câu hỏi nghiên cứu [khung trống]
│   └── nhat_ky.log                   # Nhật ký từng giai đoạn [khung trống]
│
└── tai_lieu/
    └── tu_dien_du_lieu.md            # Ý nghĩa, đơn vị và miền giá trị từng cột [khung trống]
```

## Luồng dữ liệu

- **Chuẩn bị dữ liệu** — `thu_thap/` dùng JSON có sẵn hoặc tải từ API. Bộ đệm và báo cáo của lần thu thập mới nằm trong `data/crawl_cache/`, thư mục được tạo khi chạy crawler.
- **Phân tích đồ án** — Khi hoàn thiện `chay.py`, luồng dự kiến là `data/raw/` và `data/external/` → `data/interim/` → `data/processed/` → `ket_qua/`.
- **Bảo vệ** — `BAO_CAO.pdf` và `SLIDE.pdf` sẽ đặt trong `tai_lieu/` khi nhóm hoàn thành.
