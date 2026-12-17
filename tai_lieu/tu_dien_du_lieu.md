# Từ điển Dữ liệu (Data Dictionary) — Đồ án Phân tích Cổ phiếu HOSE–HNX (2016–2025)

## 1. Bức tranh tổng quan & Luồng dữ liệu

Dữ liệu đi qua 4 chặng tuần tự, đảm bảo **dữ liệu gốc (`data/raw/`) chỉ đọc, không bao giờ bị ghi đè**:

```text
[1. Nguồn đầu vào]
    data/raw/       (JSON SSI, VNDIRECT)
    data/external/  (Lịch sử sàn)
            │
            ▼
[2. Trung gian] — data/interim/
    ├── gia_da_ghep.csv
    └── thong_ke_lam_sach.json
            │
            ▼
[3. Dữ liệu sạch] — data/processed/
    ├── gia_sach_theo_phien.csv
    └── (loi_suat_theo_phien.csv)
            │
            ▼
[4. Kết quả đầu ra] — ket_qua/
    ├── bang/
    │   ├── b1_nganh_san_nam.csv
    │   ├── b2_phan_hoa_theo_nam.csv
    │   └── b3_dong_gop_phuong_sai_nganh.csv
    ├── tom_tat.json
    └── hinh/h1..h3.png
```

### Bảng tra cứu nhanh các tệp dữ liệu trong dự án

| Tệp / Thư mục | Giai đoạn | Cấp độ một dòng (Khóa chính) | Quy mô thực tế | Vai trò chính |
| --- | --- | --- | --- | --- |
| `data/raw/source_a_stock_price/*.json` | Nguồn thô | 1 tệp / mã cổ phiếu | 111 tệp JSON | Chuỗi giá lịch sử theo ngày của từng mã từ SSI |
| `data/raw/source_b_company_profile/*.json` | Nguồn thô | 1 bản ghi / mã hoặc ngành | 2 tệp JSON | Hồ sơ doanh nghiệp và bảng phân ngành ICB từ VNDIRECT |
| `data/raw/source_c_market_index/*.json` | Nguồn thô | 1 tệp / chỉ số (`VNINDEX`, `HNXINDEX`) | 2 tệp JSON | Chuỗi ngày giao dịch chuẩn để dựng lịch phiên chung |
| `data/external/lich_su_niem_yet.csv` | Bảng tra ngoài | `(ma, tu_ngay, den_ngay)` | 122 dòng (111 mã) | Xác định chính xác cổ phiếu nằm ở sàn nào vào từng ngày |
| `data/interim/gia_da_ghep.csv` | Trung gian (`nap`) | `(ma, ngay)` *(chưa khử trùng)* | 262.542 dòng | Bảng ghép giá + ngành + sàn + số thứ tự phiên |
| `data/interim/thong_ke_lam_sach.json` | Trung gian (`lam-sach`) | Tệp JSON đơn | 1 tệp | Đếm số lỗi/khuyết tật dữ liệu đã phát hiện và xử lý |
| `data/processed/gia_sach_theo_phien.csv` | Dữ liệu sạch | `(ma, ngay)` *(duy nhất)* | 262.542 dòng | Bảng chuẩn dùng làm đầu vào cho mọi bước phân tích |
| `ket_qua/bang/b1_nganh_san_nam.csv` | Kết quả B1 | `(nganh, san, nam)` | 143 dòng | Trung vị lợi suất & độ biến động năm theo Ngành – Sàn – Năm |
| `ket_qua/bang/b2_phan_hoa_theo_nam.csv` | Kết quả B2 | `nam` | 10 dòng (2016–2025) | So sánh mức phân hóa biến động giữa Sàn và giữa Ngành |
| `ket_qua/bang/b3_dong_gop_phuong_sai_nganh.csv` | Kết quả B3 | `nganh` | 10 dòng (10 ngành) | Xếp hạng tỷ lệ đóng góp rủi ro (phương sai) của từng ngành |
| `ket_qua/tom_tat.json` | Tổng hợp | Tệp JSON đơn | 1 tệp | Tóm tắt toàn bộ số liệu trả lời câu hỏi nghiên cứu |

## 2. Quy ước chung cần biết trước khi đọc bảng

### 2.1. Khoảng thời gian nghiên cứu

Từ `2016-01-01` đến `2025-12-31` (10 năm; phiên giao dịch thực tế đầu tiên là `2016-01-04`, cuối cùng là `2025-12-31`).

### 2.2. Định dạng ngày tháng

Chuẩn ISO `YYYY-MM-DD` (ví dụ: `2021-12-31`), đã bỏ múi giờ để đồng nhất khi ghép nối.

### 2.3. Quy ước giá cổ phiếu

Dùng **giá đóng cửa đã điều chỉnh** (`gia_dong_cua_dieu_chinh`) từ SSI, đơn vị **nghìn đồng (1.000 VNĐ)**.

- *Vì sao phải dùng giá điều chỉnh?* Khi doanh nghiệp trả cổ tức tiền mặt, thưởng cổ phiếu hoặc chia tách, giá thị trường tự động giảm kỹ thuật. Giá điều chỉnh đã quy đổi lại lịch sử để phản ánh đúng tỷ suất sinh lời thực tế của nhà đầu tư, tránh tạo ra các cú sụt giá giả tạo.

### 2.4. Quy ước sàn giao dịch (`san`)

Chỉ xét 2 sàn niêm yết chính thức là `HOSE` và `HNX`.

- Các cách viết khác trong dữ liệu cũ (`HSX`, `HO CHI MINH` → `HOSE`; `HA NOI` → `HNX`) đều được tự động chuẩn hóa.
- Mọi nhãn `HOSE` hoặc `HNX` trong dữ liệu phân tích đều phải có căn cứ đối chiếu từ `lich_su_niem_yet.csv`. Nếu tại ngày đó cổ phiếu giao dịch trên UPCoM hoặc đang nghỉ chờ chuyển sàn, cột `san` sẽ để trống (`NA`).

### 2.5. Quy ước phân ngành (`nganh`)

Dùng chuẩn **ICB cấp 1** (`industry_level = 1`) gồm 10 ngành, lưu tên tiếng Anh viết hoa để đồng nhất khóa nhóm:

| Mã ICB | Giá trị cột `nganh` trong dữ liệu | Tên tiếng Việt tương ứng |
| --- | --- | --- |
| `0001` | `OIL & GAS` | Dầu khí |
| `1000` | `BASIC MATERIALS` | Nguyên vật liệu / Vật liệu cơ bản |
| `2000` | `INDUSTRIALS` | Công nghiệp |
| `3000` | `CONSUMER GOODS` | Hàng tiêu dùng |
| `4000` | `HEALTH CARE` | Y tế & Dược phẩm |
| `5000` | `CONSUMER SERVICES` | Dịch vụ tiêu dùng & Bán lẻ |
| `6000` | `TELECOMMUNICATIONS` | Viễn thông |
| `7000` | `UTILITIES` | Dịch vụ công cộng (Điện, Nước, Khí) |
| `8000` | `FINANCIALS` | Tài chính (Ngân hàng, Chứng khoán, Bảo hiểm, BĐS) |
| `9000` | `TECHNOLOGY` | Công nghệ |

### 2.6. Quy ước làm tròn

Trong các tệp CSV và JSON kết quả, số thực (`float`) được giữ nguyên độ chính xác gốc của Python/Pandas để phục vụ kiểm thử đối chiếu; khi hiển thị lên biểu đồ hoặc văn bản báo cáo mới làm tròn **1 đến 2 chữ số thập phân**.

## 3. Nhóm 1 — Dữ liệu đầu vào (`data/raw/` & `data/external/`)

### 3.1. JSON lịch sử giá cổ phiếu & chỉ số thị trường (Nguồn SSI)

- **Vị trí**: `data/raw/source_a_stock_price/<MA>.json` (111 mã) và `data/raw/source_c_market_index/{VNINDEX,HNXINDEX}.json`.

**Cấu trúc các trường quan trọng:**

| Trường JSON | Kiểu | Đơn vị | Dự án có dùng? | Giải thích dễ hiểu |
| --- | --- | --- | --- | --- |
| `code` | `string` | — | **Có** | Trạng thái phản hồi API; bắt buộc phải là `"SUCCESS"` mới được nạp. |
| `data.t` | `list[int]` | Giây (Unix UTC) | **Có** | Danh sách mốc thời gian từng phiên (ví dụ `1451865600` → `2016-01-04`). |
| `data.c` | `list[float]` | Nghìn VNĐ (cổ phiếu) / Điểm (chỉ số) | **Có** (với cổ phiếu) | Giá đóng cửa điều chỉnh ứng với từng mốc trong `data.t` (hai danh sách phải bằng độ dài). Với tệp chỉ số `VNINDEX`/`HNXINDEX`, dự án chỉ lấy `data.t` để lập lịch phiên giao dịch chung. |
| `data.o`, `h`, `l`, `v` | `list[number]` | Nghìn VNĐ / Cổ phiếu | Không | Giá mở cửa, cao nhất, thấp nhất và khối lượng khớp lệnh (lưu giữ ở bản thô để tham khảo/tái lập). |

### 3.2. JSON hồ sơ doanh nghiệp & phân ngành ICB (Nguồn VNDIRECT)

**Vị trí:**

1. `data/raw/source_b_company_profile/stocks_finfo_raw.json` (danh sách hồ sơ doanh nghiệp).
2. `data/raw/source_b_company_profile/industry_classification_raw.json` (cây phân ngành ICB các cấp).

**Các trường được trích xuất vào pipeline:**

| Tệp nguồn | Trường JSON | Kiểu | Vai trò trong dự án |
| --- | --- | --- | --- |
| `stocks_finfo_raw.json` | `code` | `string` | Mã chứng khoán (chuẩn hóa in hoa, không trùng lặp) để làm danh sách gốc khi ghép ngành. *(Lưu ý: trường `floor` trong tệp này chỉ phản ánh sàn hiện tại nên không dùng để gán sàn lịch sử).* |
| `industry_classification_raw.json` | `industryLevel` | `string` / `int` | Cấp phân ngành ICB. Dự án lọc các bản ghi có `industryLevel == "1"`. |
| `industry_classification_raw.json` | `englishName` / `vietnameseName` | `string` | Tên nhóm ngành (ưu tiên `englishName`, nếu trống mới lấy `vietnameseName`). Trong dữ liệu thô tên ngành thường dư khoảng trắng cuối như `"TECHNOLOGY "` và sẽ được cắt sạch ở bước làm sạch. |
| `industry_classification_raw.json` | `codeList` | `string` | Chuỗi liệt kê các mã thuộc ngành đó, ngăn cách bởi dấu phẩy (ví dụ: `"FPT,CMG,ELC,..."`). |

### 3.3. Bảng lịch sử niêm yết (`data/external/lich_su_niem_yet.csv`)

- **Mục đích**: Nhiều cổ phiếu chuyển sàn trong giai đoạn 2016–2025 (ví dụ `ACB`, `SHB`, `VND`, `DGC` chuyển từ HNX sang HOSE). Nếu lấy sàn hiện tại gán ngược cho quá khứ sẽ làm sai lệch kết quả so sánh biên độ sàn. Bảng này cho biết **tại mỗi khoảng ngày cụ thể, mã cổ phiếu thực sự niêm yết ở sàn nào**.

| Tên cột | Kiểu dữ liệu | Đơn vị | Miền giá trị / Ràng buộc | Cho phép trống? | Ý nghĩa & Ví dụ thực tế |
| --- | --- | --- | --- | --- | --- |
| `ma` | `string` | — | Mã chữ/số in hoa (3 ký tự), thuộc 111 mã nghiên cứu | Không | Mã chứng khoán. Ví dụ: `ACB`, `VND`, `FPT`. |
| `san` | `string` | — | Chỉ nhận `HOSE` hoặc `HNX` | Không | Sàn niêm yết chính thức trong khoảng thời gian tương ứng. |
| `tu_ngay` | `date` (`YYYY-MM-DD`) | Ngày | `<= den_ngay` | Không | Ngày bắt đầu hiệu lực của giai đoạn niêm yết trên `san` (trong phạm vi khảo sát). Ví dụ: `2016-01-04`. |
| `den_ngay` | `date` (`YYYY-MM-DD`) | Ngày | `>= tu_ngay`; các khoảng của cùng 1 mã không được chồng lấn nhau | Không | Ngày kết thúc giai đoạn niêm yết trên `san`. Ví dụ `ACB` ở `HNX` đến `2020-12-01`, nghỉ chuyển sàn vài ngày, rồi lên `HOSE` từ `2020-12-09`. |
| `nguon` | `string` | — | URL hoặc ghi chú văn bản công bố | Có *(nhưng thực tế điền đủ)* | Đường dẫn bài báo / quyết định chấp thuận niêm yết (HSX, HNX, VSDC, CafeF...) để kiểm chứng. |

## 4. Nhóm 2 — Dữ liệu trung gian & Dữ liệu sạch (`data/interim/` & `data/processed/`)

### 4.1. Bảng giá theo phiên (`gia_da_ghep.csv` và `gia_sach_theo_phien.csv`)

Đây là bảng dữ liệu trung tâm của đồ án.

- **`data/interim/gia_da_ghep.csv`**: Kết quả ngay sau bước `nap` (ghép giá + ngành + lịch sử sàn + đánh số phiên), giữ nguyên trạng dữ liệu trước khi chuẩn hóa.
- **`data/processed/gia_sach_theo_phien.csv`**: Kết quả sau bước `lam-sach` — đã chuẩn hóa chuỗi, lọc ngày trong giai đoạn `2016–2025`, loại giá `<= 0` hoặc lỗi kiểu, kiểm tra khóa `(ma, ngay)` là duy nhất và thêm cột `nam`.

| Tên cột | Kiểu dữ liệu | Đơn vị | Miền giá trị thực tế / Ràng buộc | Cho phép trống? | Giải thích dễ hiểu |
| --- | --- | --- | --- | --- | --- |
| `ma` | `string` | — | 111 mã cổ phiếu (A–Z, 0–9), viết hoa | Không | Mã chứng khoán của doanh nghiệp (ví dụ: `FPT`, `HPG`, `PVS`). |
| `ngay` | `date` (`YYYY-MM-DD`) | Ngày | `2016-01-04` → `2025-12-31` | Không | Ngày diễn ra phiên giao dịch. Tổ hợp `(ma, ngay)` là **khóa chính duy nhất**. |
| `san` | `string` | — | `HOSE`, `HNX` hoặc trống (`NA`) | **Có** | Sàn giao dịch của mã **tại đúng ngày đó** theo lịch sử niêm yết. Trống (`NA`, 5.438 dòng) khi ngày đó mã đang ở UPCoM hoặc đang trong khoảng nghỉ chuyển sàn. |
| `nganh` | `string` | — | 10 ngành ICB cấp 1 (mục 2.5) hoặc trống (`NA`) | **Có** | Nhóm ngành cấp 1 của doanh nghiệp (ví dụ: `FINANCIALS`, `BASIC MATERIALS`). |
| `gia_dong_cua_dieu_chinh` | `float` | Nghìn VNĐ | Số thực dương hữu hạn (`> 0`); thực tế từ `0.63` đến `377.08` | Không *(sau làm sạch)* | Giá đóng cửa cuối phiên đã điều chỉnh cổ tức/chia tách (ví dụ: `2.71` tương đương 2.710 đồng). |
| `phien` | `int64` | Số thứ tự | Số nguyên không âm `0` → `2499` (tăng nghiêm ngặt theo `ngay`) | Không | Số thứ tự của ngày giao dịch trên **lịch giao dịch chung toàn thị trường** (`0` là phiên `2016-01-04`, `1` là `2016-01-05`...). Dùng để biết hai dòng dữ liệu có thực sự là **2 phiên kế tiếp nhau** hay cổ phiếu bị tạm ngừng giao dịch ở giữa. |
| `nam` | `int64` | Năm | `2016` → `2025` *(chỉ có ở bảng sạch)* | Không | Năm dương lịch trích từ cột `ngay`, dùng để nhóm dữ liệu theo năm. |

### 4.2. Tệp thống kê làm sạch (`data/interim/thong_ke_lam_sach.json`)

| Khóa JSON | Kiểu | Giá trị thực tế | Ý nghĩa dễ hiểu |
| --- | --- | --- | --- |
| `so_dong_tho` | `int` | `262542` | Tổng số dòng dữ liệu ngay sau khi nạp và ghép các nguồn. |
| `so_dong_sach` | `int` | `262542` | Tổng số dòng còn lại sau khi lọc ngày, lọc giá hợp lệ và khử trùng lặp. |
| `thong_ke_lam_sach.gia_tri_thieu` | `int` | `7928` | Tổng số ô trống (`NA` hoặc chuỗi toàn khoảng trắng) phát hiện ở bảng đầu vào trước khi làm sạch (ví dụ các phiên chưa có nhãn sàn hoặc thiếu ngành ở bản ghép cũ). |
| `thong_ke_lam_sach.ban_ghi_trung` | `int` | `0` | Số dòng bị trùng cặp khóa `(ma, ngay)` đã được loại bỏ (nếu trùng khóa nhưng mâu thuẫn giá/sàn/ngành thì chương trình báo lỗi ngay). |
| `thong_ke_lam_sach.kieu_sai` | `int` | `0` | Số ô ở cột `ngay` hoặc `gia_dong_cua_dieu_chinh` có dữ liệu nhưng không thể chuyển sang kiểu ngày/số. |
| `thong_ke_lam_sach.danh_muc_chuan_hoa` | `int` | `260052` | Số ô thuộc 3 cột `ma`, `san`, `nganh` đã được sửa định dạng chữ (chủ yếu do xóa khoảng trắng thừa cuối tên ngành từ VNDIRECT như `"FINANCIALS "` → `"FINANCIALS"`). |





