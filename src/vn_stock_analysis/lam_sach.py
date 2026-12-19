"""Chuẩn hóa bảng giá và đếm các khuyết tật đã xử lý."""

from decimal import Decimal, InvalidOperation
from numbers import Real

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import DuLieuError, kiem_tra_cot
from .nap import _bo_nguon_san_cu

COT_BAT_BUOC = ("ma", "ngay", "san", "nganh", "gia_dong_cua_dieu_chinh")
KHOA_PHIEN = ["ma", "ngay"]


class BoLamSach:
    """Làm sạch bản sao bảng giá theo cấu hình của đồ án.

    Tham so:
        cau_hinh: Cấu hình khoảng ngày, sàn hợp lệ và quy tắc chuẩn hóa danh mục.

    Tra ve:
        Đối tượng BoLamSach dùng để làm sạch và đối chiếu thống kê bảng giá.

    Ngoai le:
        Không có ngoại lệ riêng khi khởi tạo với tham số đúng kiểu.
    """

    def __init__(self, cau_hinh: CauHinh) -> None:
        """Giữ cấu hình dùng trong quá trình làm sạch.

        Tham so:
            cau_hinh: Cấu hình khoảng ngày, sàn hợp lệ và bảng tra danh mục.

        Tra ve:
            None.

        Ngoai le:
            Không có ngoại lệ riêng khi tham số đúng kiểu.
        """
        self._cau_hinh = cau_hinh

    def lam_sach(self, df: pd.DataFrame) -> pd.DataFrame:
        """Chuẩn hóa bảng giá và loại các dòng có mã, ngày hoặc giá không hợp lệ.

        Tham so:
            df: Bảng giá gốc có cột phien và nhãn sàn theo lịch sử, giữ nguyên sau khi gọi.

        Tra ve:
            DataFrame mới có khóa mã-ngày duy nhất và thống kê trong attrs.
            Giữ nguyên giá trị và khoảng trống phiên, chuẩn về số nguyên.
            Bảng có thể rỗng nếu mọi dòng bị loại qua bộ lọc.

        Ngoai le:
            DuLieuError: Thiếu cột, bảng đầu vào rỗng, toàn bộ giá bị thiếu hoặc
            không đổi được sang số, phiên của dòng còn lại không hợp lệ hoặc
            không nhất quán theo ngày, trùng khóa có nhãn hoặc giá mâu thuẫn,
            hay bảng cũ có nhãn sàn chưa được xác minh.
        """
        cot_gia = list(dict.fromkeys(
            (*COT_BAT_BUOC, "phien", *self._cau_hinh.phan_tich["price_columns"])
        ))
        kiem_tra_cot(df, set(cot_gia))
        if df.empty:
            raise DuLieuError("Bảng giá rỗng")

        bang = _bo_nguon_san_cu(df).copy()
        gia_tri_thieu = int(
            bang[cot_gia].replace(r"^\s*$", pd.NA, regex=True).isna().sum().sum()
        )
        danh_muc_chuan_hoa = self._chuan_hoa_danh_muc(bang)
        kieu_sai = self._doi_kieu_gia_va_ngay(bang)
        if bang["gia_dong_cua_dieu_chinh"].isna().all():
            raise DuLieuError("Cột gia_dong_cua_dieu_chinh toàn giá trị thiếu hoặc sai kiểu")

        gia_hop_le = (
            bang["gia_dong_cua_dieu_chinh"].gt(0)
            & np.isfinite(bang["gia_dong_cua_dieu_chinh"])
        )
        trong_ky = bang["ngay"].between(
            pd.Timestamp(self._cau_hinh.tu_ngay), pd.Timestamp(self._cau_hinh.den_ngay)
        )
        bang = bang.loc[gia_hop_le & trong_ky].dropna(subset=KHOA_PHIEN)
        self._chuan_hoa_phien(bang)

        so_dong_trung = self._dem_trung_va_kiem_tra_xung_dot(bang)
        bang = bang.drop_duplicates(KHOA_PHIEN).sort_values(KHOA_PHIEN).reset_index(drop=True)
        san_hop_le = bang["san"].isin(self._cau_hinh.du_lieu["exchanges"])
        bang["san"] = bang["san"].where(san_hop_le)
        bang["nam"] = bang["ngay"].dt.year
        bang.attrs["thong_ke_lam_sach"] = {
            "gia_tri_thieu": gia_tri_thieu,
            "ban_ghi_trung": so_dong_trung,
            "kieu_sai": kieu_sai,
            "danh_muc_chuan_hoa": danh_muc_chuan_hoa,
        }
        bang.attrs["so_dong_gia_khong_hop_le"] = int((~gia_hop_le).sum())
        return bang

    def _chuan_hoa_danh_muc(self, bang: pd.DataFrame) -> int:
        bi_danh = self._cau_hinh.phan_tich["category_aliases"]
        so_o_doi = 0
        for cot in ("ma", "san", "nganh"):
            cu = bang[cot].astype("string")
            moi = cu.str.strip().str.replace(r"\s+", " ", regex=True).str.upper()
            moi = moi.replace(bi_danh.get(cot, {}))
            so_o_doi += int(cu.ne(moi).fillna(False).sum())
            bang[cot] = moi.replace("", pd.NA)
        return so_o_doi

    @staticmethod
    def _doi_kieu_gia_va_ngay(bang: pd.DataFrame) -> int:
        gia = bang["gia_dong_cua_dieu_chinh"].replace(r"^\s*$", pd.NA, regex=True)
        ngay = bang["ngay"].replace(r"^\s*$", pd.NA, regex=True)
        gia_so = pd.to_numeric(gia, errors="coerce")
        ngay_utc = pd.to_datetime(ngay, errors="coerce", format="mixed", utc=True)
        sai_gia = gia.notna() & gia_so.isna()
        sai_ngay = ngay.notna() & ngay_utc.isna()
        bang["gia_dong_cua_dieu_chinh"] = gia_so
        bang["ngay"] = ngay_utc.dt.tz_convert(None).dt.normalize()
        return int(sai_gia.sum() + sai_ngay.sum())

    @staticmethod
    def _chuan_hoa_phien(bang: pd.DataFrame) -> None:
        """Kiểm tra và giữ nguyên số phiên trên các dòng còn lại sau khi lọc."""
        cac_phien: list[int] = []
        for ma, ngay, gia_tri in bang[["ma", "ngay", "phien"]].itertuples(index=False, name=None):
            try:
                so = Decimal(gia_tri.strip()) if isinstance(gia_tri, str) else gia_tri
                if isinstance(so, (bool, np.bool_)) or not isinstance(so, (Real, Decimal)):
                    raise ValueError
                phien = int(so)
                if phien < 0 or so != phien:
                    raise ValueError
            except (InvalidOperation, ValueError, OverflowError) as exc:
                raise DuLieuError(
                    f"Cột phien của mã {ma} ngày {ngay:%Y-%m-%d} phải là số nguyên không âm"
                ) from exc
            cac_phien.append(phien)

        kieu_phien = None if cac_phien else "int64"
        bang["phien"] = pd.Series(cac_phien, index=bang.index, dtype=kieu_phien)
        lich = bang[["ngay", "phien"]].drop_duplicates().sort_values("ngay")
        ngay_truoc = None
        phien_truoc = -1
        for ngay, phien in lich.itertuples(index=False, name=None):
            if ngay == ngay_truoc:
                raise DuLieuError(f"Cột phien phải có một giá trị cho ngày {ngay:%Y-%m-%d}")
            if phien <= phien_truoc:
                raise DuLieuError(
                    f"Cột phien phải tăng nghiêm ngặt theo ngày, lỗi tại {ngay:%Y-%m-%d}"
                )
            ngay_truoc, phien_truoc = ngay, phien

    @staticmethod
    def _dem_trung_va_kiem_tra_xung_dot(bang: pd.DataFrame) -> int:
        """Đếm dòng trùng, kiểm tra xung đột và hợp nhất nhãn thiếu trên nhóm trùng."""
        trung = bang.duplicated(subset=KHOA_PHIEN, keep=False)
        if not trung.any():
            return 0

        nhom_trung = bang.loc[trung].groupby(KHOA_PHIEN)
        gia_khac_nhau = nhom_trung["gia_dong_cua_dieu_chinh"].nunique(dropna=False)
        if gia_khac_nhau.gt(1).any():
            raise DuLieuError("Khóa ma-ngay trùng với nhiều giá đóng cửa khác nhau")

        so_nhan = nhom_trung[["nganh", "san"]].nunique(dropna=True)
        for cot in so_nhan:
            xung_dot = so_nhan[cot].gt(1)
            if xung_dot.any():
                ma, ngay = so_nhan.index[xung_dot][0]
                raise DuLieuError(
                    f"Khóa ma-ngay {ma} {ngay:%Y-%m-%d}: Mâu thuẫn cột {cot}"
                )

        # Hợp nhất nhãn không thiếu duy nhất trong từng nhóm trùng để không phụ thuộc thứ tự dòng.
        bang.loc[trung, ["nganh", "san"]] = nhom_trung[["nganh", "san"]].transform("first")
        return int(bang.duplicated(subset=KHOA_PHIEN).sum())

    def thong_ke(self, truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
        """Đối chiếu hai bảng và trả về số khuyết tật đã xử lý.

        Tham so:
            truoc: Bảng gốc trước khi làm sạch, có cột phien.
            sau: Bảng đã làm sạch cần đối chiếu.

        Tra ve:
            Từ điển số nguyên gồm gia_tri_thieu, ban_ghi_trung, kieu_sai
            và danh_muc_chuan_hoa.

        Ngoai le:
            DuLieuError: Bảng trước không thể làm sạch hoặc bảng sau không khớp
            với kết quả làm sạch bảng trước.
        """
        ket_qua = self.lam_sach(truoc)
        if not ket_qua.equals(sau):
            raise DuLieuError("Bảng sau không khớp với kết quả làm sạch bảng trước")
        return ket_qua.attrs["thong_ke_lam_sach"]


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch bảng giá mà vẫn giữ nguyên bảng đầu vào.

    Tham so:
        df: Bảng giá đầu vào có cột phien.

    Tra ve:
        Bảng giá đã làm sạch có khóa mã-ngày duy nhất và thống kê trong attrs.
        Số phiên được chuẩn về số nguyên, giữ nguyên giá trị và khoảng trống.
        Bảng có thể rỗng nếu mọi dòng bị loại qua bộ lọc.

    Ngoai le:
        DuLieuError: Cấu hình không đọc được hoặc không hợp lệ, bảng thiếu cột
        hoặc rỗng, toàn bộ giá thiếu hoặc sai kiểu, phiên không hợp lệ hoặc
        không nhất quán theo ngày, hay trùng khóa với giá, ngành hoặc sàn mâu thuẫn.
    """
    return BoLamSach(CauHinh()).lam_sach(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Đối chiếu hai bảng và trả về thống kê làm sạch.

    Tham so:
        truoc: Bảng gốc trước khi làm sạch, có cột phien.
        sau: Bảng đã làm sạch cần đối chiếu.

    Tra ve:
        Từ điển số nguyên gồm gia_tri_thieu, ban_ghi_trung, kieu_sai
        và danh_muc_chuan_hoa.

    Ngoai le:
        DuLieuError: Cấu hình không đọc được hoặc không hợp lệ, bảng trước
        không thể làm sạch hoặc bảng sau không khớp kết quả làm sạch.
    """
    return BoLamSach(CauHinh()).thong_ke(truoc, sau)
