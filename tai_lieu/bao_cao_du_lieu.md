# Thu thập, nạp và làm sạch dữ liệu

**Cổ phiếu HOSE và HNX · Giai đoạn 2016–2025 · Nhóm 12**

Mỗi dòng trong bảng sạch ghi nhận giá đóng cửa của một mã trong một phiên. Khi chạy lại từ dữ liệu gốc, chương trình giữ đủ **262.542 dòng của 111 mã**, thuộc 10 ngành. Trong đó, 5.438 dòng có giá hợp lệ nhưng chưa xác định được sàn theo ngày giao dịch.

## 1. Dữ liệu đến từ đâu?

| Nguồn | Dữ liệu có trong dự án | Vai trò khi nạp |
| --- | --- | --- |
| SSI iBoard | 111 tệp JSON giá cổ phiếu | Lấy thời điểm và giá đóng cửa theo từng mã. |
| VNDIRECT Finfo | 806 hồ sơ và 185 mục phân ngành ở nhiều cấp | Ghép mã với ngành ICB cấp 1. |
| SSI iBoard | VNINDEX và HNXINDEX | Bổ sung ngày giao dịch cho lịch phiên chung. |
| Lịch sử niêm yết | 122 khoảng thời gian của 111 mã | Xác định sàn có hiệu lực tại từng ngày. |

### Cách thu thập qua API

**Giá và chỉ số.** Bộ thu thập gửi yêu cầu GET đến `https://iboard-api.ssi.com.vn/statistics/charts/history` cho từng mã và từng chỉ số. Tham số `symbol` chọn mã, `resolution=D` chọn dữ liệu ngày, còn `from` và `to` là hai mốc thời gian Unix. Kỳ cấu hình kéo dài từ 01/01/2016 đến 31/12/2025. Phiên đầu tiên quan sát được là 04/01/2016.

**Hồ sơ và ngành.** Tại `https://api-finfo.vndirect.com.vn/v4/`, bộ thu thập gọi `stocks` với bộ lọc `type:STOCK~floor:HOSE,HNX`, lấy tối đa 1.000 hồ sơ mỗi trang đến hết `totalPages`. Với `industry_classification`, mã yêu cầu trang đầu, tối đa 250 mục. Hai danh sách được lưu riêng.

**Lịch sử sàn.** Tệp `data/external/lich_su_niem_yet.csv` ghi mã, sàn, ngày đầu, ngày cuối và cột `nguon` dẫn đến tài liệu đối chiếu như thông báo doanh nghiệp, HOSE và CafeF. Chương trình đọc các khoảng đã lập sẵn, không tự tra cứu từng liên kết.

> Mã thu thập nằm ở bản Git `d16aeec`, cùng bản đưa dữ liệu thô vào kho. Bản hiện tại `51a40b2` bắt đầu từ tệp đã lưu. Báo cáo kiểm tra dữ liệu cục bộ, không gọi lại API hay xác minh độc lập từng tài liệu niêm yết.

---

## 2. Từ tệp gốc đến bảng mã–phiên

Bộ thu thập cũ dùng thời hạn chờ 30 giây, tối đa 3 lần thử và khoảng nghỉ cấu hình 0,6 giây. Khi đã có tệp, chương trình có thể đọc lại để tiếp tục công việc. Các tệp đầu vào nằm trong ba thư mục dưới `data/raw/`.

| Thư mục | Tệp được đọc |
| --- | --- |
| `source_a_stock_price/` | Một tệp cho mỗi mã, ví dụ `FPT.json`. |
| `source_b_company_profile/` | `stocks_finfo_raw.json` và `industry_classification_raw.json`. |
| `source_c_market_index/` | `VNINDEX.json` và `HNXINDEX.json`. |

### Bước 1 · Ghép thời điểm với giá

`NguonGia` bỏ khoảng trắng, viết hoa và khử trùng danh sách mã. Bộ nạp dùng 111 mã trong `tickers`, dù `target_stock_count` ghi 105. Mỗi phản hồi phải có trạng thái `SUCCESS`. Hai mảng `data.t` và `data.c` phải dài bằng nhau. Chương trình đổi giây Unix sang ngày UTC, ghép giá ở cùng vị trí rồi nối các mã theo chiều dọc.

**Ví dụ FPT.** Mốc `1451865600` và giá `7.78` tạo thành dòng FPT ngày 04/01/2016. Sau khi ghép và chuẩn hóa, dòng này thuộc HOSE, ngành TECHNOLOGY, phiên 0.

### Bước 2 · Gắn ngành theo mã

`NguonHoSo` kiểm tra mã hồ sơ rỗng hoặc trùng, lọc `industryLevel = 1` và tách `codeList` theo dấu phẩy. Tên tiếng Anh được ưu tiên, sau đó đến tiếng Việt. Nếu một mã có hai tên ngành khác nhau ở cùng cấp, chương trình dừng.

Bộ nạp ghép ngoài hồ sơ và ngành theo quan hệ một–một để giữ cả mã chỉ xuất hiện trong một danh sách. Sau đó, bảng giá được ghép trái với bảng tra theo quan hệ nhiều–một. Nhờ vậy mỗi dòng giá được giữ lại và không bị nhân lên khi gắn ngành.

### Bước 3 · Gắn sàn và đánh số phiên

Với từng mã, bộ nạp chỉ gán sàn khi ngày giao dịch nằm trong khoảng niêm yết, tính cả hai đầu. Khoảng sai ngày, sàn ngoài cấu hình hoặc hai khoảng cùng khớp một dòng giá đều gây lỗi. Dòng không khớp khoảng nào vẫn giữ giá và để trống sàn.

Lịch chung là hợp các ngày có giá và ngày từ các tệp chỉ số hiện có. Sau khi bỏ ngày trùng và sắp tăng dần, chương trình đánh số từ 0 đến 2.499. Giá trị của hai chỉ số không được ghép vào bảng giá cổ phiếu.

---

## 3. Quy tắc làm sạch và kiểm soát lỗi

`BoLamSach` làm việc trên bản sao của bảng đã ghép. Chương trình kiểm tra đủ cột, từ chối bảng rỗng và đếm ô thiếu trước khi chuẩn hóa. Chuỗi chỉ chứa khoảng trắng cũng được tính là thiếu.

| Công đoạn | Quy tắc và cách xử lý |
| --- | --- |
| Chuẩn hóa nhãn | Cắt khoảng trắng hai đầu, gộp khoảng trắng liên tiếp, viết hoa mã, sàn và ngành. Quy đổi HSX và HO CHI MINH thành HOSE, HA NOI thành HNX. Chuỗi rỗng trở thành giá trị thiếu. |
| Đổi kiểu | Chuyển giá sang số và ngày sang ngày UTC. Đếm riêng ô có dữ liệu nhưng chuyển đổi thất bại. Dừng nếu toàn bộ cột giá bị thiếu hoặc không đổi được sang số. |
| Lọc dòng | Chỉ giữ mã và ngày có giá trị, ngày trong kỳ và giá hữu hạn lớn hơn 0. Không nội suy giá hoặc tạo thêm dòng cho ngày vắng giao dịch. |
| Kiểm tra phiên | Phiên phải là số nguyên không âm. Mỗi ngày có một số phiên và số này tăng nghiêm ngặt theo ngày. Giữ nguyên khoảng trống và đối chiếu với lịch khi chạy qua dòng lệnh. |
| Xử lý trùng | Với cùng mã và ngày, dừng nếu giá khác nhau hoặc nhãn sàn, ngành mâu thuẫn. Nếu tương thích, bổ sung nhãn từ dòng cùng khóa rồi giữ một dòng. |
| Hoàn tất | Sắp theo mã và ngày, đặt nhãn sàn ngoài danh sách hợp lệ thành giá trị thiếu và tách năm từ ngày giao dịch. |

### Vì sao cần giữ khoảng trống giữa các phiên?

| Mã | Ngày giao dịch | Sàn | Phiên | Giá đóng cửa |
| --- | --- | --- | --- | --- |
| ACB | 01/12/2020 | HNX | 1.230 | 8,83 |
| ACB | 09/12/2020 | HOSE | 1.236 | 9,23 |

Hai dòng ACB đứng kế nhau trong bảng của mã này nhưng cách nhau sáu bước trên lịch chung. Vì chênh lệch phiên khác 1, bộ phân tích không tính biến động từ 8,83 lên 9,23 là lợi suất một ngày. ACB cũng có hai sàn trong năm 2020 nên năm đó không được gán cho một sàn duy nhất.

> **Cách hiểu cột giá.** Bộ nạp đặt tên `gia_dong_cua_dieu_chinh` cho trường `c` của SSI. Mã thu thập cũ ánh xạ `c` vào `close` và để trống `adjusted_close`. Dự án không tự điều chỉnh giá. Cần xác nhận quy ước của SSI trước khi kết luận giá đã phản ánh cổ tức hoặc chia tách.

---

## 4. Kết quả kiểm tra và cách tái lập

Chạy lại bước nạp và làm sạch trong thư mục riêng cho kết quả **trùng từng byte** với `data/processed/gia_sach_theo_phien.csv` trong kho. Bảng có 7 cột gồm `ma`, `ngay`, `san`, `nganh`, `gia_dong_cua_dieu_chinh`, `phien` và `nam`.

| Chỉ tiêu | Kết quả chạy lại | Ý nghĩa |
| --- | --- | --- |
| Trước và sau làm sạch | 262.542 → 262.542 | Không loại dòng nào. |
| Trùng khóa / sai kiểu | 0 / 0 | Không có dòng trùng dư hoặc ô giá, ngày đổi kiểu thất bại. |
| Ô được chuẩn hóa | 262.542 | Tất cả tên ngành có khoảng trắng cuối chuỗi. |
| Đã xác định sàn | 257.104 | HOSE có 194.441 dòng, HNX có 62.663 dòng. |
| Thiếu sàn | 5.438 (2,07%) | 10 mã bị ảnh hưởng. Các cột còn lại đầy đủ. |

### Vì sao thống kê lưu sẵn ghi 7.928 ô thiếu?

Bảng trung gian cũ thiếu 5.438 ô sàn và 2.490 ô ngành của **HBC**. HBC vắng trong danh sách hồ sơ nhưng có trong danh sách ngành INDUSTRIALS. Phép ghép ngoài hiện tại lấy được nhãn này cho cả 2.490 dòng. Vì vậy số ô thiếu giảm còn 5.438 và số ô chuẩn hóa tăng từ 260.052 lên 262.542. Đây là số ô, không phải số dòng bị xóa.

Các dòng thiếu sàn tập trung ở CTR (1.068), VIB (950), BCM (610), GEG (585), GEX (510), GVR (490), HHV (389), HBC (324), TDM (304) và POW (208). Khi so sánh theo sàn, bộ phân tích chỉ xác minh một mã trong một năm nếu mọi dòng đều có cùng một sàn. Nhãn ngành được áp dụng cố định theo mã trong cả kỳ.

### Tái lập từ thư mục gốc

```bash
python chay.py --giai-doan nap
python chay.py --giai-doan lam-sach
```

Chạy theo thứ tự trên để tạo lại `gia_da_ghep.csv` và `lich_phien.csv` trong `data/interim/`, rồi cập nhật `thong_ke_lam_sach.json` tại đó và bảng sạch trong `data/processed/`. Bản lưu trong Git thiếu tệp lịch nên cần nạp trước. Các lệnh này sẽ ghi lại tệp đầu ra.

> **Đối chiếu mã nguồn.** Xem `cau_hinh.yaml`, `chay.py` và các tệp trong `src/vn_stock_analysis/` gồm `nap.py` (dòng 114–352), `lam_sach.py` (44–179), `phan_tich.py` (103–134). Để xem bộ thu thập cũ, dùng `git show d16aeec:chay_crawler.py` và tra các lớp trong `src/*_crawler.py` ở cùng bản Git.
