"""Tính lợi suất, biến động năm và mức phân hóa giữa ngành và sàn."""

from itertools import combinations
from math import isclose, sqrt
from statistics import mean

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lam_sach import COT_BAT_BUOC
from .lop_co_so import DuLieuError, kiem_tra_cot

KHOA_MA_NAM = ["ma", "nam"]
KHOA_NGANH_SAN_NAM = ["nganh", "san", "nam"]
GIA = "gia_dong_cua_dieu_chinh"


def ranh_phien_theo_nam(lich_phien: pd.DatetimeIndex) -> pd.DataFrame:
    """Lấy số thứ tự phiên đầu và cuối năm từ lịch phiên đầy đủ.

    Tham so:
        lich_phien: Lịch chung dùng để đánh số cột phien, kể cả những phiên
            không còn dòng giá trong mẫu phân tích. Phiên đầu lịch có số 0.
    Tra ve:
        Bảng có chỉ mục là năm, gồm phien_dau và phien_cuoi.
    """
    lich = lich_phien.dropna().unique().sort_values()
    phien = pd.Series(np.arange(len(lich)), index=lich.year)
    return phien.groupby(level=0).agg(phien_dau="first", phien_cuoi="last")


class BoPhanTich:
    """Tính các chỉ tiêu của nhiệm vụ 2 từ bảng giá theo phiên đã làm sạch."""

    def __init__(self, cau_hinh: CauHinh, *, lich_phien: pd.DatetimeIndex | None = None) -> None:
        """Đọc các ngưỡng tính toán và nhận lịch dùng để đánh số phiên.

        Tham so:
            cau_hinh: Cấu hình của đồ án.
            lich_phien: Lịch chung đầy đủ đã dùng để gán cột phien. Các ngày
                là duy nhất, tăng dần, không có giờ hoặc múi giờ, đánh số từ 0.
                Nếu bảng giá có thể thiếu phiên đầu hoặc cuối năm, truyền đúng
                lịch gốc do BoNap.nap_kem_lich() trả về trước khi lọc bảng giá.
        Tra ve:
            None.
        Ngoai le:
            DuLieuError: Khi lịch hoặc các ngưỡng tính toán không hợp lệ.
        """
        if lich_phien is not None and (
            not isinstance(lich_phien, pd.DatetimeIndex)
            or lich_phien.empty
            or lich_phien.hasnans
            or not lich_phien.is_unique
            or not lich_phien.is_monotonic_increasing
            or lich_phien.tz is not None
            or not lich_phien.equals(lich_phien.normalize())
        ):
            raise DuLieuError(
                "Lịch phiên phải là DatetimeIndex không rỗng gồm các ngày duy nhất, "
                "tăng dần, không thiếu và không có giờ hoặc múi giờ"
            )
        self._cau_hinh = cau_hinh
        self._lich_phien = lich_phien.copy(deep=True) if lich_phien is not None else None
        self._cua_so = self._so_nguyen("annual_endpoint_window", 1)
        self._so_loi_suat = self._so_nguyen("minimum_daily_returns", 2)
        self._so_ma = self._so_nguyen("minimum_symbols_per_cell", 1)
        self._he_so_nam = sqrt(self._so_nguyen("trading_days_per_year", 1))
        self._cac_san = list(dict.fromkeys(cau_hinh.du_lieu["exchanges"]))

    def _so_nguyen(self, khoa: str, toi_thieu: int) -> int:
        gia_tri = self._cau_hinh.phan_tich.get(khoa)
        if type(gia_tri) is not int or gia_tri < toi_thieu:
            raise DuLieuError(f"analysis.{khoa} phải là số nguyên từ {toi_thieu} trở lên")
        return gia_tri

    def theo_ma_nam(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính lợi suất và biến động theo từng mã-năm.

        Tham so:
            df: Bảng giá có cột phien đánh số theo lịch chung. Khi không truyền
                lich_phien, bộ phân tích lấy phiên nhỏ nhất và lớn nhất còn trong
                bảng làm mốc từng năm. Bảng phải còn hai mốc trên lịch gốc để xác
                định đúng cửa sổ đầu và cuối năm.
        Tra ve:
            Một dòng mỗi mã-năm. Chỉ tiêu ở đơn vị phần trăm, kèm số lợi suất
            ngày hợp lệ, nhãn sàn và cờ xác minh theo lịch sử niêm yết.
        Ngoai le:
            DuLieuError: Bảng rỗng, thiếu cột, khóa không hợp lệ, phiên không khớp lịch
                hoặc toàn bộ giá sai.
        """
        bang = self._chuan_bi(df)
        nhom = bang.groupby(KHOA_MA_NAM, sort=True)

        dau_nam, cuoi_nam = self._moc_phien_nam(bang)
        dau_cua_so = bang["phien"].sub(dau_nam).between(0, self._cua_so - 1)
        cuoi_cua_so = cuoi_nam.sub(bang["phien"]).between(0, self._cua_so - 1)
        bang["gia_dau"] = bang[GIA].where(dau_cua_so)
        bang["gia_cuoi"] = bang[GIA].where(cuoi_cua_so)
        bang["phien_gia_dau"] = bang["phien"].where(bang["gia_dau"].notna())
        bang["phien_gia_cuoi"] = bang["phien"].where(bang["gia_cuoi"].notna())

        lien_tiep = nhom["phien"].diff().eq(1)
        loi_suat = bang[GIA].div(nhom[GIA].shift()).sub(1).mul(100)
        bang["loi_suat_ngay"] = loi_suat.where(lien_tiep & np.isfinite(loi_suat))

        ket_qua = nhom.agg(
            san=("san", "first"),
            so_san=("san", "nunique"),
            thieu_san=("san", lambda cot: cot.isna().any()),
            nganh=("nganh", "first"),
            so_nganh=("nganh", "nunique"),
            gia_dau=("gia_dau", "first"),
            gia_cuoi=("gia_cuoi", "last"),
            phien_gia_dau=("phien_gia_dau", "first"),
            phien_gia_cuoi=("phien_gia_cuoi", "last"),
            so_loi_suat_ngay=("loi_suat_ngay", "count"),
            bien_dong_ngay=("loi_suat_ngay", "std"),
        )
        mot_san = ket_qua["so_san"].eq(1) & ~ket_qua["thieu_san"]
        ket_qua["san"] = ket_qua["san"].where(mot_san)
        ket_qua["san_da_xac_minh"] = mot_san
        ket_qua["nganh"] = ket_qua["nganh"].where(ket_qua["so_nganh"].eq(1))

        loi_suat_nam = ket_qua["gia_cuoi"].div(ket_qua["gia_dau"]).sub(1).mul(100)
        hai_phien = ket_qua["phien_gia_cuoi"].gt(ket_qua["phien_gia_dau"])
        ket_qua["loi_suat_nam_pct"] = loi_suat_nam.where(hai_phien & np.isfinite(loi_suat_nam))
        bien_dong_nam = ket_qua["bien_dong_ngay"].mul(self._he_so_nam)
        du_loi_suat = ket_qua["so_loi_suat_ngay"].ge(self._so_loi_suat)
        ket_qua["bien_dong_nam_pct"] = bien_dong_nam.where(
            du_loi_suat & np.isfinite(bien_dong_nam)
        )
        return ket_qua.reset_index()[[
            "ma", "nam", "nganh", "san", "san_da_xac_minh",
            "gia_dau", "gia_cuoi", "phien_gia_dau", "phien_gia_cuoi",
            "so_loi_suat_ngay", "loi_suat_nam_pct", "bien_dong_nam_pct",
        ]]

    def _moc_phien_nam(self, bang: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
        """Tra mốc đầu cuối năm và kiểm tra ngày, số phiên theo lịch chung."""
        if self._lich_phien is None:
            phien_theo_nam = bang.groupby("nam")["phien"]
            return phien_theo_nam.transform("min"), phien_theo_nam.transform("max")

        phien_theo_lich = self._lich_phien.get_indexer(bang["ngay"])
        thieu_ngay = phien_theo_lich == -1
        if thieu_ngay.any():
            ngay = bang.loc[thieu_ngay, "ngay"].iloc[0]
            raise DuLieuError(f"Ngày {ngay:%Y-%m-%d} không có trong lịch phiên")

        sai_phien = bang["phien"].ne(phien_theo_lich)
        if sai_phien.any():
            ngay = bang.loc[sai_phien, "ngay"].iloc[0]
            raise DuLieuError(f"Cột phien không khớp lịch phiên tại ngày {ngay:%Y-%m-%d}")

        ranh = ranh_phien_theo_nam(self._lich_phien)
        return bang["nam"].map(ranh["phien_dau"]), bang["nam"].map(ranh["phien_cuoi"])

    def _chuan_bi(self, df: pd.DataFrame) -> pd.DataFrame:
        """Kiểm tra và chuẩn hóa bảng giá trước khi tính.

        Tham so:
            df: Bảng giá có đủ cột bắt buộc, trong đó phien là cột bắt buộc
                theo hợp đồng dữ liệu đã chốt (bảng sạch của lam_sach luôn có).
        Tra ve:
            Bản sao đã chuẩn hóa, không sửa bảng đầu vào.
        Ngoai le:
            DuLieuError: Thiếu cột, bảng rỗng, khóa hỏng hoặc phien sai.
        """
        kiem_tra_cot(df, set(COT_BAT_BUOC) | {"phien"})
        if df.empty:
            raise DuLieuError("Bảng giá rỗng")

        bang = df[[*COT_BAT_BUOC, "phien"]].copy()
        bang["ngay"] = (
            pd.to_datetime(bang["ngay"], errors="coerce", format="mixed", utc=True)
            .dt.tz_convert(None).dt.normalize()
        )
        for cot in ("ma", "san", "nganh"):
            bang[cot] = bang[cot].astype("string").str.strip().str.upper().replace("", pd.NA)
        if bang[["ma", "ngay"]].isna().any().any() or bang.duplicated(["ma", "ngay"]).any():
            raise DuLieuError("Khóa ma-ngay phải đầy đủ và duy nhất")

        phien_goc = bang["phien"]
        co_boolean = pd.api.types.is_bool_dtype(phien_goc) or (
            not pd.api.types.is_numeric_dtype(phien_goc)
            and any(isinstance(gia_tri, (bool, np.bool_)) for gia_tri in phien_goc)
        )
        if co_boolean:
            raise DuLieuError(
                "Cột phien phải chứa số thứ tự phiên nguyên không âm, không nhận boolean"
            )
        phien = pd.to_numeric(phien_goc, errors="coerce")
        hop_le = np.isfinite(phien) & phien.ge(0) & phien.mod(1).eq(0)
        if not hop_le.fillna(False).all():
            raise DuLieuError("Cột phien phải chứa số thứ tự phiên nguyên không âm")
        bang["phien"] = phien
        lich = bang[["ngay", "phien"]].drop_duplicates().sort_values("ngay")
        if lich["ngay"].duplicated().any() or not lich["phien"].diff().iloc[1:].gt(0).all():
            raise DuLieuError("Cột phien phải tăng theo ngày và có một giá trị cho mỗi ngày")

        gia = pd.to_numeric(bang[GIA], errors="coerce")
        bang[GIA] = gia.where(np.isfinite(gia) & gia.gt(0))
        if bang[GIA].isna().all():
            raise DuLieuError("Cột gia_dong_cua_dieu_chinh toàn giá trị thiếu hoặc không hợp lệ")

        bang["san"] = bang["san"].where(bang["san"].isin(self._cac_san))
        bang["nam"] = bang["ngay"].dt.year
        return bang.sort_values(["ma", "phien"])

    def tong_hop(self, df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
        """Tổng hợp các chỉ tiêu cấp mã-năm theo những cột được chọn.

        Tham so:
            df: Bảng giá theo phiên đã làm sạch.
            theo: Danh sách cột nhóm lấy từ ma, nganh, san, nam.
        Tra ve:
            Trung vị và số mã hợp lệ riêng cho từng chỉ tiêu. Trung vị thiếu
            khi nhóm có ít mã hơn ngưỡng cấu hình. Nếu nhóm theo sàn, chỉ
            tính các mã-năm có sàn đã xác minh từ lịch sử niêm yết.
        Ngoai le:
            DuLieuError: Bảng đầu vào hoặc danh sách cột nhóm không hợp lệ.
        """
        hop_le = {"ma", *KHOA_NGANH_SAN_NAM}
        if not theo or len(set(theo)) != len(theo) or not set(theo) <= hop_le:
            raise DuLieuError("Chọn các cột nhóm khác nhau từ ma, nganh, san, nam")
        return self._tong_hop(self.theo_ma_nam(df), theo)

    def _tong_hop(self, ma_nam: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
        if "san" in theo:
            ma_nam = ma_nam.loc[ma_nam["san_da_xac_minh"]]
        bang = ma_nam.assign(
            ma_loi_suat=ma_nam["ma"].where(ma_nam["loi_suat_nam_pct"].notna()),
            ma_bien_dong=ma_nam["ma"].where(ma_nam["bien_dong_nam_pct"].notna()),
        )
        ket_qua = bang.groupby(theo, as_index=False).agg(
            trung_vi_loi_suat_pct=("loi_suat_nam_pct", "median"),
            trung_vi_bien_dong_pct=("bien_dong_nam_pct", "median"),
            so_ma_loi_suat=("ma_loi_suat", "nunique"),
            so_ma_bien_dong=("ma_bien_dong", "nunique"),
        )
        for chi_tieu in ("loi_suat", "bien_dong"):
            cot = f"trung_vi_{chi_tieu}_pct"
            ket_qua[cot] = ket_qua[cot].where(ket_qua[f"so_ma_{chi_tieu}"].ge(self._so_ma))
        return ket_qua

    def phan_hoa(self, df: pd.DataFrame) -> pd.DataFrame:
        """So sánh mức phân hóa biến động theo sàn và theo ngành ở từng năm.

        Tham so:
            df: Bảng giá theo phiên đã làm sạch.
        Tra ve:
            Bảng có một dòng cho mỗi năm trong cấu hình, gồm hai chênh lệch
            tính bằng điểm phần trăm, số ngành chung đủ mẫu và trạng thái so sánh.
            Năm không có dòng giá cũng được ghi là thiếu dữ liệu.
        Ngoai le:
            DuLieuError: Bảng giá hoặc lược đồ không hợp lệ.
        """
        ma_nam = self.theo_ma_nam(df)
        bang = self._tong_hop(ma_nam, KHOA_NGANH_SAN_NAM)
        return self._phan_hoa(bang)

    def _phan_hoa(self, bang: pd.DataFrame) -> pd.DataFrame:
        if len(self._cac_san) != 2:
            raise DuLieuError("So sánh phân hóa cần đúng hai sàn trong cấu hình")
        trung_vi = bang.pivot(
            index=["nam", "nganh"], columns="san", values="trung_vi_bien_dong_pct"
        ).reindex(columns=self._cac_san)
        trung_vi = trung_vi.dropna()
        theo_nam = dict(list(trung_vi.groupby(level="nam")))

        nam_dau = self._cau_hinh.tu_ngay.year
        nam_cuoi = self._cau_hinh.den_ngay.year
        ket_qua = []
        for nam in range(nam_dau, nam_cuoi + 1):
            nganh_chung = theo_nam.get(nam, trung_vi.iloc[:0])
            so_nganh = len(nganh_chung)
            giua_san = giua_nganh = np.nan
            trang_thai = "thieu_du_lieu"
            if so_nganh >= 2:
                hose, hnx = self._cac_san
                giua_san = (nganh_chung[hose] - nganh_chung[hnx]).abs().mean()
                giua_nganh = mean(
                    mean(abs(a - b) for a, b in combinations(nganh_chung[san], 2))
                    for san in self._cac_san
                )
                if isclose(giua_san, giua_nganh, rel_tol=0, abs_tol=1e-9):
                    trang_thai = "bang_nhau"
                elif giua_nganh > giua_san:
                    trang_thai = "nganh_manh_hon"
                else:
                    trang_thai = "san_manh_hon"
            ket_qua.append({
                "nam": nam,
                "so_nganh_chung": so_nganh,
                "giua_san_diem_pct": giua_san,
                "giua_nganh_diem_pct": giua_nganh,
                "trang_thai": trang_thai,
            })
        return pd.DataFrame(ket_qua)

    def tra_loi_cau_hoi(self, df: pd.DataFrame) -> dict[str, object]:
        """Tóm tắt lợi suất, biến động và mức phân hóa của nhiệm vụ 2.

        Tham so:
            df: Bảng giá theo phiên đã làm sạch.
        Tra ve:
            Từ điển số liệu tóm tắt cho hai vế, có thể ghi trực tiếp vào JSON.
            Số năm thiếu dữ liệu tính cả năm có trong cấu hình nhưng vắng dòng giá.
            Các số bình quân phân hóa chỉ dùng năm có đủ cả hai số đo B2. Nếu
            không có năm đủ dữ liệu thì bỏ các khóa bình quân và chênh lệch.
        Ngoai le:
            DuLieuError: Bảng giá hoặc lược đồ không hợp lệ.
        """
        ma_nam = self.theo_ma_nam(df)
        bang = self._tong_hop(ma_nam, KHOA_NGANH_SAN_NAM)
        phan_hoa = self._phan_hoa(bang)
        dem = phan_hoa["trang_thai"].value_counts()
        thieu_du_lieu = int(dem.get("thieu_du_lieu", 0))
        ket_qua = {
            "so_nam_du_du_lieu": len(phan_hoa) - thieu_du_lieu,
            "so_nam_nganh_manh_hon": int(dem.get("nganh_manh_hon", 0)),
            "so_nam_san_manh_hon": int(dem.get("san_manh_hon", 0)),
            "so_nam_bang_nhau": int(dem.get("bang_nhau", 0)),
            "so_nam_thieu_du_lieu": thieu_du_lieu,
            "so_ma_nam_khong_gan_duoc_mot_san": int(ma_nam["san"].isna().sum()),
            # Theo hợp đồng mới, nhãn sàn có giá trị đã có căn cứ lịch sử.
            "so_ma_nam_gan_san_chua_xac_minh": 0,
        }
        du_so_do = phan_hoa[["giua_san_diem_pct", "giua_nganh_diem_pct"]].dropna()
        if not du_so_do.empty:
            giua_san_binh_quan = float(du_so_do["giua_san_diem_pct"].mean())
            giua_nganh_binh_quan = float(du_so_do["giua_nganh_diem_pct"].mean())
            ket_qua.update({
                "giua_san_binh_quan_diem_pct": giua_san_binh_quan,
                "giua_nganh_binh_quan_diem_pct": giua_nganh_binh_quan,
                "san_tru_nganh_binh_quan_diem_pct": giua_san_binh_quan - giua_nganh_binh_quan,
            })

        for chi_tieu in ("loi_suat", "bien_dong"):
            cot = f"trung_vi_{chi_tieu}_pct"
            du_mau = bang.dropna(subset=[cot])
            if not du_mau.empty:
                dong = du_mau.loc[du_mau[cot].idxmax()]
                ket_qua[f"{chi_tieu}_cao_nhat_nhom"] = (
                    f"{dong['nganh']} / {dong['san']} / {dong['nam']}"
                )
                ket_qua[f"{chi_tieu}_cao_nhat_pct"] = float(dong[cot])
                ket_qua[f"{chi_tieu}_cao_nhat_so_ma"] = int(dong[f"so_ma_{chi_tieu}"])
        return ket_qua


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tổng hợp lợi suất và biến động theo những cột được chỉ định.

    Tham so:
        df: Bảng giá theo phiên đã làm sạch, còn phiên đầu và cuối trên lịch
            chung của từng năm. Nếu bảng có thể thiếu các mốc đó, khởi tạo
            BoPhanTich với lich_phien từ BoNap.nap_kem_lich() rồi gọi phương
            thức tong_hop.
        theo: Danh sách cột nhóm lấy từ ma, nganh, san, nam.
    Tra ve:
        Trung vị và số mã hợp lệ cho mỗi chỉ tiêu của từng nhóm.
    Ngoai le:
        DuLieuError: Khi lược đồ, dữ liệu hoặc cấu hình không hợp lệ.
    """
    return BoPhanTich(CauHinh()).tong_hop(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tóm tắt kết quả của hai vế phân tích thuộc nhiệm vụ 2.

    Tham so:
        df: Bảng giá theo phiên đã làm sạch, còn phiên đầu và cuối trên lịch
            chung của từng năm. Nếu bảng có thể thiếu các mốc đó, khởi tạo
            BoPhanTich với lich_phien từ BoNap.nap_kem_lich() rồi gọi phương
            thức tra_loi_cau_hoi.
    Tra ve:
        Số liệu tóm tắt có thể ghi trực tiếp vào JSON.
    Ngoai le:
        DuLieuError: Khi lược đồ, dữ liệu hoặc cấu hình không hợp lệ.
    """
    return BoPhanTich(CauHinh()).tra_loi_cau_hoi(df)

################quanghungcode tiep nha
NHAN_CHUA_PHAN_NGANH = "UNCLASSIFIED"
COT_RUI_RO = {"ma", "ngay", "nganh", "phien", GIA}
COT_DONG_GOP = [
    "nganh", "so_ma", "ty_trong_binh_quan_pct", "dong_gop_pct", "hang", "trang_thai",
]
 
 
class BoRuiRo:
    """Tính phần đóng góp phương sai của từng ngành trong danh mục mẫu.

    Các mã có lợi suất hợp lệ nhận trọng số bằng nhau trong mỗi phiên.
    Bảng B3 lưu tỷ trọng bình quân, tỷ lệ đóng góp và thứ hạng của từng ngành.
    """
 
    def __init__(self, cau_hinh: CauHinh) -> None:
        """Đọc các ngưỡng của khâu rủi ro từ mục analysis.
 
        Tham so:
            cau_hinh: Cấu hình của đồ án.
        Tra ve:
            None.
        Ngoai le:
            DuLieuError: Khi ngưỡng thiếu, sai kiểu hoặc không đạt giá trị tối thiểu.
        """
        self._cau_hinh = cau_hinh
        self._so_ma = self._so_nguyen("minimum_portfolio_symbols", 2)
        self._so_phien = self._so_nguyen("minimum_daily_returns", 2)
        self._dung_sai = self._so_thuc("variance_tolerance")
 
    def _so_nguyen(self, khoa: str, toi_thieu: int) -> int:
        """Đọc số nguyên từ cấu hình analysis, yêu cầu giá trị từ toi_thieu trở lên."""
        gia_tri = self._cau_hinh.phan_tich.get(khoa)
        if type(gia_tri) is not int or gia_tri < toi_thieu:
            raise DuLieuError(f"analysis.{khoa} phải là số nguyên từ {toi_thieu} trở lên")
        return gia_tri
 
    def _so_thuc(self, khoa: str) -> float:
        """Đọc số hữu hạn không âm từ cấu hình analysis và trả về kiểu float."""
        gia_tri = self._cau_hinh.phan_tich.get(khoa)
        if type(gia_tri) not in (int, float) or not np.isfinite(gia_tri) or gia_tri < 0:
            raise DuLieuError(f"analysis.{khoa} phải là số không âm")
        return float(gia_tri)
 
    def tinh_theo_san_xac_minh(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính B3 từ các cặp phiên có sàn đã xác minh và thuộc cấu hình.

        Tham so:
            df: Bảng giá sạch có mã, ngày, ngành, giá đóng cửa điều chỉnh, cột san
                theo lịch sử niêm yết và cột phien trên lịch phiên chung.
                Với bảng cũ có nguon_san, chỉ dùng dòng lấy sàn từ lịch sử niêm yết.
        Tra ve:
            Bảng B3 có một dòng mỗi ngành, kèm tỷ trọng bình quân và tỷ lệ đóng góp (%).
        Ngoai le:
            DuLieuError: Thiếu cột, dữ liệu giá không hợp lệ, không có dòng thuộc
                sàn hợp lệ hoặc số phiên đủ mẫu thấp hơn ngưỡng trong cấu hình.
        """
        kiem_tra_cot(df, COT_RUI_RO | {"san"})
        san = df["san"].astype("string").str.strip().str.upper()
        hop_le = san.isin(self._cau_hinh.du_lieu["exchanges"])
        if "nguon_san" in df:
            hop_le &= df["nguon_san"].eq("lich_su_niem_yet").fillna(False)
        if not hop_le.any():
            raise DuLieuError("Không có phiên thuộc sàn đã xác minh trong cấu hình để tính B3")

        return self.tinh(df.loc[hop_le])

    def tinh(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính đóng góp phương sai theo ngành của danh mục mẫu trọng số bằng nhau.
 
        Mỗi phiên, danh mục giữ trọng số bằng nhau cho các mã có lợi suất hợp lệ.
        Lợi suất phần của ngành k là tổng lợi suất của các mã trong ngành chia cho số
        mã của danh mục, nên các phần ngành cộng lại đúng bằng lợi suất danh mục.
        Đóng góp của ngành k là hiệp phương sai của phần ngành với lợi suất danh mục
        chia cho phương sai danh mục. Mọi ngành dùng chung một tập phiên.
 
        Tham so:
            df: Bảng giá sạch bắt buộc có ma, ngay, nganh, gia_dong_cua_dieu_chinh
                và phien. Giữ nguyên số phiên của lịch chung khi lọc dữ liệu.
        Tra ve:
            Một dòng mỗi ngành có mã tham gia danh mục, xếp giảm dần theo tỷ lệ
            đóng góp (%). Đóng góp âm được giữ nguyên. Tỷ lệ để trống khi phương sai
            bằng 0 hoặc dương nhưng không vượt ngưỡng cấu hình, với trạng thái
            tương ứng. Số phiên và phương sai nằm trong attrs.
        Ngoai le:
            DuLieuError: Bảng rỗng, thiếu cột, khóa hoặc số phiên không hợp lệ, toàn bộ
                giá sai, dữ liệu chưa đủ mẫu hoặc tổng đóng góp lệch khỏi 100%.
        """
        bang = self._chuan_bi(df)
        loi_suat = self._ma_tran_loi_suat(bang)
        nganh = self._nganh_theo_ma(bang).reindex(loi_suat.columns).to_numpy(dtype=object)
 
        co_gia = loi_suat.notna()
        so_ma_phien = co_gia.sum(axis=1)
        dung = so_ma_phien.ge(self._so_ma)
        if int(dung.sum()) < self._so_phien:
            raise DuLieuError(
                f"Chỉ có {int(dung.sum())} phiên với ít nhất {self._so_ma} mã có lợi suất, "
                f"cần tối thiểu {self._so_phien} phiên"
            )
        so_phien_thieu_ma = int((so_ma_phien.gt(0) & ~dung).sum())
        loi_suat, co_gia, so_ma_phien = loi_suat.loc[dung], co_gia.loc[dung], so_ma_phien[dung]
 
        ma_tham_gia = co_gia.any(axis=0)
        nganh = nganh[ma_tham_gia.to_numpy()]
        loi_suat = loi_suat.loc[:, ma_tham_gia]
        co_gia = co_gia.loc[:, ma_tham_gia]

        phan_nganh = loi_suat.fillna(0.0).T.groupby(nganh).sum().T.div(so_ma_phien, axis=0)
        trong_so = co_gia.T.groupby(nganh).sum().T.div(so_ma_phien, axis=0)
        loi_suat_dm = phan_nganh.sum(axis=1)
        phuong_sai = float(loi_suat_dm.var(ddof=1))
 
        ket_qua = pd.DataFrame({
            "so_ma": pd.Series(co_gia.any(axis=0).to_numpy()).groupby(nganh).sum().astype(int),
            "ty_trong_binh_quan_pct": trong_so.mean().mul(100),
        })
        hop_le = phuong_sai > self._dung_sai
        trang_thai = "hop_le"
        if hop_le:
            hiep = phan_nganh.apply(lambda cot: cot.cov(loi_suat_dm))
            ket_qua["dong_gop_pct"] = hiep.div(phuong_sai).mul(100)
        else:
            ket_qua["dong_gop_pct"] = np.nan
            trang_thai = (
                "phuong_sai_bang_0" if phuong_sai == 0 else "phuong_sai_khong_vuot_nguong"
            )
        ket_qua["hang"] = ket_qua["dong_gop_pct"].rank(ascending=False, method="min")
        ket_qua["hang"] = ket_qua["hang"].astype("Int64")
        ket_qua["trang_thai"] = trang_thai
        ket_qua = ket_qua.rename_axis("nganh").reset_index()
        ket_qua = ket_qua.sort_values(
            ["dong_gop_pct", "nganh"], ascending=[False, True], na_position="last"
        ).reset_index(drop=True)[COT_DONG_GOP]
 
        if hop_le and not self.kiem_tra_tong(ket_qua):
            raise DuLieuError("Tổng đóng góp các ngành lệch khỏi 100%")
        ket_qua.attrs.update({
            "so_phien": int(len(loi_suat)),
            "so_phien_bi_loai_thieu_ma": so_phien_thieu_ma,
            "so_ma_danh_muc": int(ma_tham_gia.sum()),
            "phuong_sai_danh_muc": phuong_sai,
        })
        return ket_qua
 
    def _chuan_bi(self, df: pd.DataFrame) -> pd.DataFrame:
        """Kiểm tra bảng giá và giữ số thứ tự phiên trên bản sao dùng để tính B3."""
        kiem_tra_cot(df, COT_RUI_RO)
        if df.empty:
            raise DuLieuError("Bảng giá rỗng")
 
        bang = df[sorted(COT_RUI_RO)].copy()
        bang["ngay"] = (
            pd.to_datetime(bang["ngay"], errors="coerce", format="mixed", utc=True)
            .dt.tz_convert(None).dt.normalize()
        )
        for cot in ("ma", "nganh"):
            bang[cot] = bang[cot].astype("string").str.strip().str.upper().replace("", pd.NA)
        if bang[["ma", "ngay"]].isna().any().any() or bang.duplicated(["ma", "ngay"]).any():
            raise DuLieuError("Khóa ma-ngay phải đầy đủ và duy nhất")
 
        phien = pd.to_numeric(bang["phien"], errors="coerce")
        if not (np.isfinite(phien) & phien.ge(0) & phien.mod(1).eq(0)).fillna(False).all():
            raise DuLieuError("Cột phien phải chứa số thứ tự phiên nguyên không âm")
        bang["phien"] = phien
        lich = bang[["ngay", "phien"]].drop_duplicates().sort_values("ngay")
        if (
            lich["ngay"].duplicated().any()
            or lich["phien"].duplicated().any()
            or not lich["phien"].is_monotonic_increasing
        ):
            raise DuLieuError("Cột phien phải tăng theo ngày và có một giá trị cho mỗi ngày")
 
        gia = pd.to_numeric(bang[GIA], errors="coerce")
        bang[GIA] = gia.where(np.isfinite(gia) & gia.gt(0))
        if bang[GIA].isna().all():
            raise DuLieuError("Cột gia_dong_cua_dieu_chinh toàn giá trị thiếu hoặc không hợp lệ")
        return bang.sort_values(["ma", "phien"])
 
    @staticmethod
    def _ma_tran_loi_suat(bang: pd.DataFrame) -> pd.DataFrame:
        """Lập ma trận phiên × mã với lợi suất từ các cặp giá ở hai phiên liền kề."""
        nhom = bang.groupby("ma")
        lien_tiep = nhom["phien"].diff().eq(1)
        loi_suat = bang[GIA].div(nhom[GIA].shift()).sub(1)
        bang = bang.assign(loi_suat=loi_suat.where(lien_tiep & np.isfinite(loi_suat)))
        return bang.pivot(index="phien", columns="ma", values="loi_suat")
 
    @staticmethod
    def _nganh_theo_ma(bang: pd.DataFrame) -> pd.Series:
        """Lấy ngành theo mã, gán UNCLASSIFIED nếu thiếu nhãn hoặc có nhiều nhãn ngành."""
        nhom = bang.groupby("ma")["nganh"]
        nganh = nhom.first().where(nhom.nunique().le(1))
        return nganh.fillna(NHAN_CHUA_PHAN_NGANH)
 
    @staticmethod
    def kiem_tra_tong(bang: pd.DataFrame, dung_sai_pct: float = 1e-6) -> bool:
        """Kiểm tra tổng đóng góp các ngành xấp xỉ 100%.
 
        Tham so:
            bang: Kết quả của tinh.
            dung_sai_pct: Sai số tuyệt đối cho phép, tính bằng điểm phần trăm.
        Tra ve:
            True nếu tổng đóng góp cách 100 không quá dung_sai_pct. Trả về False
            khi tổng vượt dung sai hoặc có đóng góp thiếu.
        Ngoai le:
            KeyError: Bảng thiếu cột dong_gop_pct.
        """
        tong = bang["dong_gop_pct"].sum(skipna=False)
        return bool(np.isfinite(tong) and abs(tong - 100.0) <= dung_sai_pct)
 
    @staticmethod
    def ket_luan(bang: pd.DataFrame) -> str:
        """Viết kết luận về ngành đóng góp phương sai cao nhất.
 
        Tham so:
            bang: Kết quả của tinh.
        Tra ve:
            Câu kết luận nêu ngành đứng đầu, tỷ lệ đóng góp, tỷ trọng bình quân và
            các ngành đóng góp âm nếu có. Nếu mọi tỷ lệ đều thiếu, giải thích
            vì sao đóng góp không xác định.
        Ngoai le:
            KeyError: Bảng thiếu cột cần dùng để viết kết luận.
        """
        if bang["dong_gop_pct"].isna().all():
            phuong_sai = bang.attrs.get("phuong_sai_danh_muc")
            if phuong_sai == 0:
                return (
                    "Không kết luận được: phương sai của danh mục mẫu bằng 0 "
                    "nên đóng góp của các ngành không xác định."
                )
            if phuong_sai is not None:
                return (
                    "Không kết luận được: phương sai của danh mục mẫu dương nhưng không vượt "
                    "ngưỡng cấu hình nên đóng góp của các ngành không xác định."
                )
            return "Không kết luận được: tỷ lệ đóng góp của các ngành không xác định."
        dau = bang.loc[bang["dong_gop_pct"].idxmax()]
        cau = (
            f"Ngành {dau['nganh']} đứng đầu, đóng góp {dau['dong_gop_pct']:.1f}% phương sai "
            f"của danh mục mẫu, so với tỷ trọng bình quân {dau['ty_trong_binh_quan_pct']:.1f}%."
        )
        am = bang.loc[bang["dong_gop_pct"].lt(0)]
        if not am.empty:
            cac_nganh = ", ".join(f"{d.nganh} ({d.dong_gop_pct:.1f}%)" for d in am.itertuples())
            cau += f" Các ngành có đóng góp âm, tức làm giảm phương sai danh mục: {cac_nganh}."
        return cau
 
    @staticmethod
    def tom_tat(bang: pd.DataFrame) -> dict[str, object]:
        """Gom số liệu của nhiệm vụ 3 thành từ điển có thể ghi vào JSON.
 
        Tham so:
            bang: Kết quả của tinh.
        Tra ve:
            Từ điển chứa số phiên, số mã, tổng đóng góp (None nếu chưa xác định)
            và số ngành đóng góp âm.
            Các số liệu về ngành đứng đầu có mặt khi bảng có tỷ lệ đóng góp hợp lệ.
        Ngoai le:
            KeyError: Bảng thiếu cột hoặc thuộc tính cần để lập tóm tắt.
        """
        tong_dong_gop = bang["dong_gop_pct"].sum(skipna=False)
        ket_qua: dict[str, object] = {
            "so_phien_danh_muc": int(bang.attrs["so_phien"]),
            "so_ma_danh_muc": int(bang.attrs["so_ma_danh_muc"]),
            "so_nganh_dong_gop_am": int(bang["dong_gop_pct"].lt(0).sum()),
            "tong_dong_gop_pct": float(tong_dong_gop) if pd.notna(tong_dong_gop) else None,
        }
        if bang["dong_gop_pct"].notna().any():
            dau = bang.loc[bang["dong_gop_pct"].idxmax()]
            ket_qua["nganh_dong_gop_cao_nhat"] = str(dau["nganh"])
            ket_qua["dong_gop_cao_nhat_pct"] = float(dau["dong_gop_pct"])
            ket_qua["ty_trong_binh_quan_nganh_dau_pct"] = float(dau["ty_trong_binh_quan_pct"])
        return ket_qua
