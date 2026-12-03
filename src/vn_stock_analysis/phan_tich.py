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
GIA = "gia_dong_cua"


class BoPhanTich:
    """Tính các chỉ tiêu của nhiệm vụ 2 từ bảng giá theo phiên đã làm sạch."""

    def __init__(self, cau_hinh: CauHinh) -> None:
        """Đọc các ngưỡng tính toán từ mục analysis.

        Tham so:
            cau_hinh: Cấu hình của đồ án.
        Ngoai le:
            DuLieuError: Khi ngưỡng thiếu, sai kiểu hoặc không đạt giá trị tối thiểu.
        """
        self._cau_hinh = cau_hinh
        self._cua_so = self._so_nguyen("annual_endpoint_window", 1)
        self._so_loi_suat = self._so_nguyen("minimum_daily_returns", 2)
        self._so_ma = self._so_nguyen("minimum_symbols_per_cell", 1)
        self._he_so_nam = sqrt(self._so_nguyen("trading_days_per_year", 1))
        self._cac_san = ["HOSE", "HNX"]

    def _so_nguyen(self, khoa: str, toi_thieu: int) -> int:
        gia_tri = self._cau_hinh.phan_tich.get(khoa)
        if type(gia_tri) is not int or gia_tri < toi_thieu:
            raise DuLieuError(f"analysis.{khoa} phải là số nguyên từ {toi_thieu} trở lên")
        return gia_tri

    def theo_ma_nam(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính lợi suất và biến động theo từng mã–năm.

        Tham so:
            df: Bảng giá có đủ các phiên của lịch chung trong các năm cần phân tích.
                Cột phien, nếu có, là số thứ tự phiên chung do bộ nạp tạo.
        Tra ve:
            Một dòng mỗi mã–năm. Chỉ tiêu ở đơn vị phần trăm, kèm số lợi suất
            ngày hợp lệ, nhãn sàn và cờ xác minh theo lịch sử niêm yết.
        Ngoai le:
            DuLieuError: Bảng rỗng, thiếu cột, khóa không hợp lệ hoặc toàn bộ giá sai.
        """
        bang = self._chuan_bi(df)
        nhom = bang.groupby(KHOA_MA_NAM, sort=True)

        # Tìm hai cửa sổ trên lịch chung trước khi xét giá hợp lệ của riêng từng mã.
        phien_theo_nam = bang.groupby("nam")["phien"]
        dau_nam = phien_theo_nam.transform("min")
        cuoi_nam = phien_theo_nam.transform("max")
        dau_cua_so = bang["phien"].sub(dau_nam).lt(self._cua_so)
        cuoi_cua_so = cuoi_nam.sub(bang["phien"]).lt(self._cua_so)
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
            san_da_xac_minh=("san_da_xac_minh", "all"),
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
        ket_qua["san_da_xac_minh"] &= mot_san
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

    def _chuan_bi(self, df: pd.DataFrame) -> pd.DataFrame:
        kiem_tra_cot(df, set(COT_BAT_BUOC))
        if df.empty:
            raise DuLieuError("Bảng giá rỗng")

        cot_tuy_chon = [cot for cot in ("phien", "nguon_san") if cot in df.columns]
        bang = df[[*COT_BAT_BUOC, *cot_tuy_chon]].copy()
        bang["ngay"] = (
            pd.to_datetime(bang["ngay"], errors="coerce", format="mixed", utc=True)
            .dt.tz_convert(None).dt.normalize()
        )
        for cot in ("ma", "san", "nganh"):
            bang[cot] = bang[cot].astype("string").str.strip().str.upper().replace("", pd.NA)
        if bang[["ma", "ngay"]].isna().any().any() or bang.duplicated(["ma", "ngay"]).any():
            raise DuLieuError("Khóa ma–ngay phải đầy đủ và duy nhất")

        if "phien" in bang:
            phien = pd.to_numeric(bang["phien"], errors="coerce")
            hop_le = np.isfinite(phien) & phien.ge(0) & phien.mod(1).eq(0)
            if not hop_le.fillna(False).all():
                raise DuLieuError("Cột phien phải chứa số thứ tự phiên nguyên không âm")
            bang["phien"] = phien
            lich = bang[["ngay", "phien"]].drop_duplicates().sort_values("ngay")
            if lich["ngay"].duplicated().any() or not lich["phien"].diff().iloc[1:].gt(0).all():
                raise DuLieuError("Cột phien phải tăng theo ngày và có một giá trị cho mỗi ngày")
        else:
            bang["phien"] = pd.factorize(bang["ngay"], sort=True)[0]

        gia = pd.to_numeric(bang[GIA], errors="coerce")
        bang[GIA] = gia.where(np.isfinite(gia) & gia.gt(0))
        if bang[GIA].isna().all():
            raise DuLieuError("Cột gia_dong_cua toàn giá trị thiếu hoặc không hợp lệ")

        bang["san"] = bang["san"].where(bang["san"].isin(self._cac_san))
        bang["san_da_xac_minh"] = False
        if "nguon_san" in bang:
            bang["san_da_xac_minh"] = bang["nguon_san"].eq("lich_su_niem_yet").fillna(False)
        bang["nam"] = bang["ngay"].dt.year
        return bang.sort_values(["ma", "phien"])

    def tong_hop(self, df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
        """Tổng hợp các chỉ tiêu cấp mã–năm theo những cột được chọn.

        Tham so:
            df: Bảng giá theo phiên đã làm sạch.
            theo: Danh sách cột nhóm lấy từ ma, nganh, san, nam.
        Tra ve:
            Trung vị và số mã hợp lệ riêng cho từng chỉ tiêu. Trung vị thiếu
            khi nhóm có ít mã hơn ngưỡng cấu hình.
        Ngoai le:
            DuLieuError: Bảng đầu vào hoặc danh sách cột nhóm không hợp lệ.
        """
        hop_le = {"ma", *KHOA_NGANH_SAN_NAM}
        if not theo or len(set(theo)) != len(theo) or not set(theo) <= hop_le:
            raise DuLieuError("Chọn các cột nhóm khác nhau từ ma, nganh, san, nam")
        return self._tong_hop(self.theo_ma_nam(df), theo)

    def _tong_hop(self, ma_nam: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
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
            Bảng theo năm, gồm hai chênh lệch tính bằng điểm phần trăm,
            số ngành chung đủ mẫu và trạng thái so sánh.
        Ngoai le:
            DuLieuError: Bảng giá hoặc lược đồ không hợp lệ.
        """
        ma_nam = self.theo_ma_nam(df)
        bang = self._tong_hop(ma_nam, KHOA_NGANH_SAN_NAM)
        return self._phan_hoa(bang, sorted(ma_nam["nam"].unique()))

    def _phan_hoa(self, bang: pd.DataFrame, cac_nam: list[int]) -> pd.DataFrame:
        trung_vi = bang.pivot(
            index=["nam", "nganh"], columns="san", values="trung_vi_bien_dong_pct"
        ).reindex(columns=self._cac_san)
        trung_vi = trung_vi.dropna()
        theo_nam = dict(list(trung_vi.groupby(level="nam")))

        ket_qua = []
        for nam in cac_nam:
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
        Ngoai le:
            DuLieuError: Bảng giá hoặc lược đồ không hợp lệ.
        """
        ma_nam = self.theo_ma_nam(df)
        bang = self._tong_hop(ma_nam, KHOA_NGANH_SAN_NAM)
        phan_hoa = self._phan_hoa(bang, sorted(ma_nam["nam"].unique()))
        dem = phan_hoa["trang_thai"].value_counts()
        thieu_du_lieu = int(dem.get("thieu_du_lieu", 0))
        ket_qua = {
            "so_nam_du_du_lieu": len(phan_hoa) - thieu_du_lieu,
            "so_nam_nganh_manh_hon": int(dem.get("nganh_manh_hon", 0)),
            "so_nam_san_manh_hon": int(dem.get("san_manh_hon", 0)),
            "so_nam_bang_nhau": int(dem.get("bang_nhau", 0)),
            "so_nam_thieu_du_lieu": thieu_du_lieu,
            "so_ma_nam_khong_gan_duoc_mot_san": int(ma_nam["san"].isna().sum()),
            "so_ma_nam_gan_san_chua_xac_minh": int(
                (ma_nam["san"].notna() & ~ma_nam["san_da_xac_minh"]).sum()
            ),
        }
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
        df: Bảng giá theo phiên đã làm sạch.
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
        df: Bảng giá theo phiên đã làm sạch.
    Tra ve:
        Số liệu tóm tắt có thể ghi trực tiếp vào JSON.
    Ngoai le:
        DuLieuError: Khi lược đồ, dữ liệu hoặc cấu hình không hợp lệ.
    """
    return BoPhanTich(CauHinh()).tra_loi_cau_hoi(df)
