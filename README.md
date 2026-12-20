# Phân tích Cổ phiếu HOSE–HNX (2016–2025)

Đồ án **Nhóm 12** phân tích tỷ suất sinh lời, độ biến động và đóng góp rủi ro theo ngành trên hai sàn giao dịch **HOSE** và **HNX** trong giai đoạn **2016–2025** (111 mã cổ phiếu, 2.500 phiên giao dịch, 262.542 bản ghi giá theo ngày).

## Câu hỏi nghiên cứu

> Trong giai đoạn 2016–2025, tỷ suất sinh lời và độ biến động giá cổ phiếu khác nhau như thế nào giữa các nhóm ngành trên sàn HOSE và HNX; trong đó độ biến động phân hóa mạnh hơn theo biên độ sàn giao dịch hay đặc thù ngành, và nhóm ngành nào kéo rủi ro biến động toàn thị trường lên cao nhất?

## Thành viên Nhóm 12

| MSSV | Họ tên | Phụ trách chính |
| --- | --- | --- |
| 24110121 | Nguyễn Hải Anh | Thu thập, nạp, làm sạch dữ liệu (`cau_hinh.py`, `lop_co_so.py`, `nap.py`, `lam_sach.py`) và kiểm thử |
| 24110161 | Đặng Thanh Hòa | Phân tích lợi suất, biến động, phân hóa B1–B2 (`BoPhanTich`), lịch sử niêm yết và kiểm thử |
| 24110166 | Nguyễn Quang Hùng | Đóng góp phương sai ngành B3 (`BoRuiRo`), vẽ biểu đồ (`bieu_do.py`) và kiểm thử |
| 24110179 | Huỳnh Thế Khải | Tích hợp CLI (`chay.py`), `__init__.py`, rà soát logic, `nhat_ky.log` và `tom_tat.json` |

Chi tiết mô-đun, lớp, notebook và số commit xem tại [PHAN_CONG.md](PHAN_CONG.md).

## Cài đặt

Khuyến nghị dùng môi trường ảo Python mới:

```bash
python -m venv .venv
source .venv/bin/activate      # Linux/macOS
# .venv\Scripts\activate       # Windows
pip install -r requirements.txt
```

Thư viện chính trong [`requirements.txt`](requirements.txt): `pandas`, `numpy`, `PyYAML`, `matplotlib`, `seaborn`, `pytest`, `ipykernel`.

## Cách chạy

### 1. Chạy toàn bộ pipeline (offline)

Từ thư mục gốc của dự án:

```bash
python chay.py
```

### 2. Chạy từng giai đoạn riêng lẻ

`chay.py` hỗ trợ hai tham số `--giai-doan` (mặc định: `tat-ca`) và `--cau-hinh` (mặc định: `cau_hinh.yaml`):

```bash
python chay.py --giai-doan nap         # data/raw/ + data/external/ -> data/interim/
python chay.py --giai-doan lam-sach    # data/interim/ -> data/processed/ + thong_ke_lam_sach.json
python chay.py --giai-doan phan-tich   # data/processed/ -> ket_qua/bang/b1..b3.csv
python chay.py --giai-doan bieu-do     # ket_qua/bang/ -> ket_qua/hinh/h1..h3.png
python chay.py --giai-doan tat-ca      # Chạy đủ 4 bước và xuất ket_qua/tom_tat.json
```

### 3. Chạy kiểm thử tự động

```bash
python -m pytest
```

Bộ kiểm thử chạy hoàn toàn offline với dữ liệu mẫu nhỏ trong `tests/du_lieu_mau/`, gồm 5 tệp: `test_nap.py`, `test_lam_sach.py`, `test_phan_tich.py`, `test_rui_ro.py`, `test_bieu_do.py`.

## Luồng dữ liệu

```text
data/raw/ + data/external/ (chỉ đọc)
        │
        ▼  [nap.py]
data/interim/ (gia_da_ghep.csv, lich_phien.csv)
        │
        ▼  [lam_sach.py]
data/processed/gia_sach_theo_phien.csv + data/interim/thong_ke_lam_sach.json
        │
        ▼  [phan_tich.py]
ket_qua/bang/ (b1_nganh_san_nam.csv, b2_phan_hoa_theo_nam.csv, b3_dong_gop_phuong_sai_nganh.csv)
        │
        ▼  [bieu_do.py]
ket_qua/hinh/ (h1..h3.png) + ket_qua/tom_tat.json + ket_qua/nhat_ky.log
```

- **Dữ liệu nguồn (`data/raw/` & `data/external/`):** giá đóng cửa điều chỉnh từ SSI (đơn vị nghìn VNĐ), hồ sơ và phân ngành ICB cấp 1 (10 ngành) từ VNDIRECT, chuỗi chỉ số `VNINDEX`/`HNXINDEX` để dựng lịch phiên chung (`0..2499`), và `lich_su_niem_yet.csv` để gán đúng sàn theo từng ngày.
- **Sáu hàm công khai** được xuất từ `src.vn_stock_analysis`: `nap_du_lieu`, `lam_sach`, `thong_ke_lam_sach`, `tong_hop`, `tra_loi_cau_hoi`, `ve_bieu_do`.

## Tóm tắt kết quả chính

Theo [`ket_qua/tom_tat.json`](ket_qua/tom_tat.json):

- **Chất lượng dữ liệu:** `262.542` dòng thô → `262.542` dòng sạch (`ban_ghi_trung = 0`, `kieu_sai = 0`, `gia_tri_thieu = 5.438` ô thiếu `san` khi cổ phiếu chưa lên sàn chính thức hoặc đang nghỉ chuyển sàn, `danh_muc_chuan_hoa = 262.542`).
- **B1 — Lợi suất & biến động theo ngành–sàn–năm:** lợi suất trung vị cao nhất là `FINANCIALS / HNX / 2021` (**+169,58%**, 7 mã); biến động trung vị cao nhất là `OIL & GAS / HNX / 2022` (**71,74%**, 3 mã).
- **B2 — Phân hóa theo sàn vs theo ngành (10 năm đủ dữ liệu):** phân hóa theo **sàn mạnh hơn trong 6 năm** (trung bình **7,76** điểm %) và theo **ngành mạnh hơn trong 4 năm** (trung bình **5,78** điểm %), chênh lệch trung bình **1,98** điểm %.
- **B3 — Đóng góp phương sai danh mục (2.499 phiên, 111 mã):** ngành **`FINANCIALS`** đóng góp rủi ro cao nhất với **39,45%** (tỷ trọng bình quân **35,24%**); tổng đóng góp 10 ngành xấp xỉ **100,00%**, không có ngành đóng góp âm.

## Cấu trúc thư mục

```text
vn-stock-analysis/
├── cau_hinh.yaml                # Cấu hình mã, giai đoạn, đường dẫn và ngưỡng phân tích
├── chay.py                      # Điểm vào CLI chạy từng bước hoặc toàn bộ pipeline
├── requirements.txt             # Danh sách thư viện Python
├── PHAN_CONG.md                 # Bảng phân công và số commit của nhóm
├── data/
│   ├── raw/                     # Dữ liệu gốc SSI & VNDIRECT (chỉ đọc)
│   ├── external/                # Bảng lịch sử niêm yết theo sàn
│   ├── interim/                 # Dữ liệu ghép trung gian, lịch phiên và thống kê làm sạch
│   └── processed/               # Bảng sạch gia_sach_theo_phien.csv
├── src/vn_stock_analysis/       # Gói mã nguồn chính (cau_hinh, lop_co_so, nap, lam_sach, phan_tich, bieu_do)
├── tests/                       # 5 bộ kiểm thử đơn vị và dữ liệu mẫu offline
├── notebooks/                   # 5 notebook khảo sát, EDA, phân tích và kiểm tra độ nhạy
├── ket_qua/                     # Bảng CSV (bang/), biểu đồ PNG (hinh/), tom_tat.json, nhat_ky.log
└── tai_lieu/                    # Từ điển dữ liệu (tu_dien_du_lieu.md) và tài liệu đi kèm
```

## Tài liệu liên quan

- [tai_lieu/tu_dien_du_lieu.md](tai_lieu/tu_dien_du_lieu.md) — Ý nghĩa, đơn vị và ràng buộc từng cột dữ liệu.
- [PHAN_CONG.md](PHAN_CONG.md) — Phân công công việc, mô-đun phụ trách và số commit.
- [README_CAU_TRUC.md](README_CAU_TRUC.md) — Mô tả chi tiết cây thư mục của đồ án.
