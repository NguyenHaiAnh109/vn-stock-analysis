"""Đọc CSV đã ghép hoặc kết hợp giá, hồ sơ và lịch sử niêm yết từ dữ liệu nguồn."""

import logging
from pathlib import Path

import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import DuLieuError, NguonDuLieu, kiem_tra_cot

LOGGER = logging.getLogger(__name__)


def _doc_csv(tep: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(tep)
    except (OSError, ValueError) as exc:
        raise DuLieuError(f"Tệp {tep.name}: {exc}") from exc


def _bo_nguon_san_cu(bang: pd.DataFrame) -> pd.DataFrame:
    """Bỏ cột nguồn cũ khi mọi nhãn sàn đều được khai báo là từ lịch sử."""
    if "nguon_san" not in bang:
        return bang

    co_san = bang["san"].astype("string").str.strip().fillna("").ne("")
    tu_lich_su = bang["nguon_san"].eq("lich_su_niem_yet").fillna(False)
    if (co_san & ~tu_lich_su).any():
        raise DuLieuError(
            "Bảng cũ có nhãn sàn chưa xác minh trong nguon_san. "
            "Cần nạp lại từ raw hoặc đối chiếu lịch sử niêm yết trước khi bỏ cột nguồn."
        )
    return bang.drop(columns="nguon_san")


def _ngay_phien(payload: dict, tep: Path) -> pd.DatetimeIndex:
    du_lieu = payload.get("data")
    if payload.get("code") != "SUCCESS" or not isinstance(du_lieu, dict):
        raise DuLieuError(f"Tệp {tep.name}: Phản hồi giá không thành công")

    moc_thoi_gian = du_lieu.get("t")
    if not isinstance(moc_thoi_gian, list):
        raise DuLieuError(f"Tệp {tep.name}: Thiếu danh sách thời điểm t")

    thoi_diem = pd.to_datetime(moc_thoi_gian, unit="s", errors="coerce", utc=True)
    return thoi_diem.tz_convert(None).normalize()


class NguonGia(NguonDuLieu):
    """Đọc giá đóng cửa điều chỉnh SSI theo từng mã cổ phiếu.

    Tham so:
        cac_ma: Danh sách mã cổ phiếu cần đọc.

    Tra ve:
        Đối tượng NguonGia dùng để nạp bảng giá theo phiên.

    Ngoai le:
        Không có ngoại lệ riêng khi khởi tạo với tham số đúng kiểu.
    """

    def __init__(self, cac_ma: list[str]) -> None:
        """Chuẩn hóa danh sách mã và bỏ mã trùng.

        Tham so:
            cac_ma: Danh sách mã cổ phiếu từ cấu hình.

        Tra ve:
            None.

        Ngoai le:
            Không có ngoại lệ riêng khi tham số đúng kiểu.
        """
        cac_ma_chuan = [ma.strip().upper() for ma in cac_ma]
        # Bỏ mã trùng và giữ thứ tự xuất hiện đầu tiên.
        self._cac_ma = list(dict.fromkeys(cac_ma_chuan))

    def __len__(self) -> int:
        """Đếm số mã cổ phiếu cần đọc.

        Tham so:
            Không có tham số ngoài đối tượng hiện tại.

        Tra ve:
            Số mã sau khi chuẩn hóa và bỏ mã trùng.

        Ngoai le:
            Không có.
        """
        return len(self._cac_ma)

    def nap(self, thu_muc: Path) -> pd.DataFrame:
        """Đọc từng tệp giá SSI và nối thành bảng mã-phiên.

        Tham so:
            thu_muc: Thư mục JSON giá, mỗi mã tương ứng một tệp.

        Tra ve:
            DataFrame gồm ma, ngay và gia_dong_cua_dieu_chinh.

        Ngoai le:
            DuLieuError: Danh sách mã rỗng, JSON không đọc được hoặc sai cấu trúc,
            hay số giá không khớp số mốc thời gian.
        """
        if len(self) == 0:
            raise DuLieuError("Danh sách mã giá rỗng")

        cac_bang_gia = []
        for ma in self._cac_ma:
            bang_gia = self._nap_ma(thu_muc, ma)
            cac_bang_gia.append(bang_gia)
        return pd.concat(cac_bang_gia, ignore_index=True)

    def _nap_ma(self, thu_muc: Path, ma: str) -> pd.DataFrame:
        tep = thu_muc / f"{ma}.json"
        phan_hoi = self.doc_json(tep, dict)
        ngay = _ngay_phien(phan_hoi, tep)
        gia_dong_cua = phan_hoi["data"].get("c")
        if not isinstance(gia_dong_cua, list) or len(gia_dong_cua) != len(ngay):
            raise DuLieuError(f"Tệp {tep.name}: Số giá đóng cửa c không khớp số thời điểm t")
        return pd.DataFrame({"ma": ma, "ngay": ngay, "gia_dong_cua_dieu_chinh": gia_dong_cua})


class NguonHoSo(NguonDuLieu):
    """Đọc và hợp nhất hồ sơ doanh nghiệp với ngành ICB theo mã.

    Tham so:
        cap_nganh: Cấp ICB cần đọc.
        tep_ho_so: Đường dẫn tệp hồ sơ tính từ thư mục nguồn.
        tep_nganh: Đường dẫn tệp phân ngành tính từ thư mục nguồn.

    Tra ve:
        Đối tượng NguonHoSo dùng để nạp bảng hồ sơ và ngành.

    Ngoai le:
        Không có ngoại lệ riêng khi khởi tạo với tham số đúng kiểu.
    """

    def __init__(self, cap_nganh: int, tep_ho_so: Path, tep_nganh: Path) -> None:
        """Lưu cấp ICB và đường dẫn hai tệp nguồn.

        Tham so:
            cap_nganh: Cấp ICB cần đọc.
            tep_ho_so: Đường dẫn tệp hồ sơ tính từ thư mục nguồn.
            tep_nganh: Đường dẫn tệp phân ngành tính từ thư mục nguồn.

        Tra ve:
            None.

        Ngoai le:
            Không có ngoại lệ riêng khi tham số đúng kiểu.
        """
        self._cap_nganh = cap_nganh
        self._tep_ho_so = tep_ho_so
        self._tep_nganh = tep_nganh

    def nap(self, thu_muc: Path) -> pd.DataFrame:
        """Đọc hồ sơ và ghép ngoài với bảng ngành ICB theo mã.

        Tham so:
            thu_muc: Thư mục chứa hai tệp VNDIRECT.

        Tra ve:
            DataFrame gồm ma và nganh.
            Mỗi mã có mặt ở ít nhất một nguồn có một dòng. Trường thiếu giữ giá trị thiếu.

        Ngoai le:
            DuLieuError: JSON không đọc được hoặc sai cấu trúc, hồ sơ thiếu cột,
            thiếu hoặc trùng mã, hay một mã có nhiều ngành cùng cấp.
        """
        tep = thu_muc / self._tep_ho_so
        ho_so = pd.DataFrame(self.doc_json(tep, list))
        kiem_tra_cot(ho_so, {"code"})
        ho_so = ho_so[["code"]].rename(columns={"code": "ma"})
        ho_so["ma"] = ho_so["ma"].astype("string").str.strip().str.upper()
        if ho_so["ma"].isna().any() or ho_so["ma"].eq("").any():
            raise DuLieuError(f"Tệp {tep.name}: Có hồ sơ thiếu mã")
        if ho_so["ma"].duplicated().any():
            raise DuLieuError(f"Tệp {tep.name}: Có mã hồ sơ trùng")

        bang_tra_nganh = pd.DataFrame.from_records(
            list(self._doc_nganh(thu_muc / self._tep_nganh).items()),
            columns=["ma", "nganh"],
        )
        return ho_so.merge(bang_tra_nganh, on="ma", how="outer", validate="one_to_one")

    def _doc_nganh(self, tep: Path) -> dict[str, str]:
        nganh: dict[str, str] = {}
        for dong in self.doc_json(tep, list):
            if not isinstance(dong, dict):
                raise DuLieuError(f"Tệp {tep.name}: Mỗi bản ghi ngành phải là một đối tượng JSON")
            if str(dong.get("industryLevel")) != str(self._cap_nganh):
                continue
            ten = dong.get("englishName") or dong.get("vietnameseName") or ""
            danh_sach_ma = dong.get("codeList") or ""
            if not isinstance(ten, str) or not isinstance(danh_sach_ma, str):
                raise DuLieuError(f"Tệp {tep.name}: Tên ngành và codeList phải là chuỗi")
            for ma in danh_sach_ma.split(","):
                ma = ma.strip().upper()
                if not ma:
                    continue
                if ma in nganh and nganh[ma].strip() != ten.strip():
                    raise DuLieuError(f"Tệp {tep.name}: Mã {ma} có nhiều ngành ở cùng cấp")
                nganh[ma] = ten
        return nganh


class BoNap:
    """Nạp bảng giá và bổ sung thông tin ngành, sàn và phiên từ dữ liệu nguồn.

    Tham so:
        gia: Bộ đọc giá.
        ho_so: Bộ đọc hồ sơ và ngành.
        cau_hinh: Cấu hình vị trí nguồn và lịch sử niêm yết.

    Tra ve:
        Đối tượng BoNap dùng để đọc CSV hoặc ghép dữ liệu nguồn.

    Ngoai le:
        Không có ngoại lệ riêng khi khởi tạo với tham số đúng kiểu.
    """

    def __init__(self, gia: NguonDuLieu, ho_so: NguonDuLieu, cau_hinh: CauHinh) -> None:
        """Lưu các bộ đọc và cấu hình dùng khi nạp dữ liệu.

        Tham so:
            gia: Bộ đọc giá.
            ho_so: Bộ đọc hồ sơ và ngành.
            cau_hinh: Cấu hình vị trí nguồn và lịch sử niêm yết.

        Tra ve:
            None.

        Ngoai le:
            Không có ngoại lệ riêng khi tham số đúng kiểu.
        """
        self._gia = gia
        self._ho_so = ho_so
        self._cau_hinh = cau_hinh

    def nap_kem_lich(self, duong_dan: Path) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
        """Ghép dữ liệu từ thư mục raw và trả về kèm lịch phiên chung đầy đủ.

        Tham so:
            duong_dan: Đường dẫn thư mục chứa dữ liệu nguồn raw.

        Tra ve:
            Cặp (bang_gia, lich_phien), trong đó bang_gia theo lược đồ cấu hình
            và lich_phien là DatetimeIndex gồm các ngày giao dịch duy nhất, tăng dần,
            đã dùng để gán chỉ số cột phien (bắt đầu từ 0).

        Ngoai le:
            DuLieuError: Đường dẫn không phải thư mục, đường dẫn nguồn sai hoặc
            tệp nguồn hay lịch sử niêm yết thiếu, không hợp lệ.
            pandas.errors.MergeError: Bảng hồ sơ từ bộ đọc không có mã duy nhất.
        """
        if not duong_dan.is_dir():
            raise DuLieuError(f"Đường dẫn nguồn phải là thư mục raw: {duong_dan}")

        cot_gia = self._cau_hinh.phan_tich["price_columns"]
        thu_muc_gia = self._thu_muc_nguon(duong_dan, "raw_stock_dir")
        bang_gia = self._gia.nap(thu_muc_gia)
        thu_muc_ho_so = self._thu_muc_nguon(duong_dan, "raw_profile_dir")
        bang_ho_so = self._ho_so.nap(thu_muc_ho_so)

        # Giữ cả những dòng giá chưa tìm được hồ sơ theo mã.
        bang_da_ghep = bang_gia.merge(bang_ho_so, on="ma", how="left", validate="many_to_one")
        self._gan_san(bang_da_ghep)

        lich_phien = self._lich_phien(bang_da_ghep, duong_dan)
        bang_da_ghep["phien"] = lich_phien.get_indexer(bang_da_ghep["ngay"])
        return bang_da_ghep[cot_gia], lich_phien

    def nap(self, duong_dan: Path) -> pd.DataFrame:
        """Đọc CSV đã ghép hoặc ghép dữ liệu từ thư mục raw.

        Tham so:
            duong_dan: Đường dẫn một tệp CSV hoặc thư mục chứa dữ liệu nguồn.

        Tra ve:
            Bảng giá theo cấu hình có sàn tại ngày giao dịch và chỉ số phiên.
            Dữ liệu raw giữ nguyên dòng giá chưa xác định được sàn.

        Ngoai le:
            DuLieuError: Tệp không đọc được, thiếu cột, nhãn sàn trong CSV sai
            hợp đồng, đường dẫn nguồn sai hoặc tệp lịch sử thiếu hay không hợp lệ.
            pandas.errors.MergeError: Bảng hồ sơ từ bộ đọc không có mã duy nhất.
        """
        cot_gia = self._cau_hinh.phan_tich["price_columns"]
        if duong_dan.is_file():
            bang = _doc_csv(duong_dan)
            kiem_tra_cot(bang, set(cot_gia))
            bang = _bo_nguon_san_cu(bang)
            san = bang["san"].astype("string")
            san_hop_le = san.isna() | san.isin(self._cau_hinh.du_lieu["exchanges"])
            if not san_hop_le.all():
                raise DuLieuError(f"Tệp {duong_dan.name}: Cột san có nhãn ngoài cấu hình")
            return bang[cot_gia].assign(san=san)

        bang, _ = self.nap_kem_lich(duong_dan)
        return bang

    def _thu_muc_nguon(self, duong_dan: Path, khoa: str) -> Path:
        raw = self._cau_hinh.duong_dan("raw_dir")
        nguon = self._cau_hinh.duong_dan(khoa)
        if not nguon.is_relative_to(raw):
            raise DuLieuError(f"paths.{khoa} phải nằm trong paths.raw_dir")
        return duong_dan / nguon.relative_to(raw)

    def _gan_san(self, df: pd.DataFrame) -> None:
        tep_lich_su = self._cau_hinh.duong_dan("listing_history")
        if not tep_lich_su.is_file():
            raise DuLieuError(f"Thiếu tệp lịch sử niêm yết: {tep_lich_su}")

        df["san"] = pd.Series(pd.NA, index=df.index, dtype="string")
        self._gan_lich_su(df, tep_lich_su)

    def _lich_phien(self, df: pd.DataFrame, duong_dan: Path) -> pd.DatetimeIndex:
        lich = pd.DatetimeIndex(df["ngay"].dropna().unique())
        thu_muc = self._thu_muc_nguon(duong_dan, "raw_index_dir")
        for chi_so in self._cau_hinh.du_lieu["indices"]:
            tep = thu_muc / f"{chi_so['code']}.json"
            if tep.is_file():
                moc = _ngay_phien(NguonDuLieu.doc_json(tep, dict), tep).dropna()
                LOGGER.info("%s: bỏ %d mốc phiên trùng", tep.name, int(moc.duplicated().sum()))
                lich = lich.union(moc.unique())
        return lich.sort_values()

    def _gan_lich_su(self, df: pd.DataFrame, tep: Path) -> None:
        lich_su = _doc_csv(tep)
        kiem_tra_cot(lich_su, {"ma", "san", "tu_ngay", "den_ngay"})
        for cot in ("tu_ngay", "den_ngay"):
            lich_su[cot] = pd.to_datetime(lich_su[cot], errors="coerce").dt.normalize()

        da_gan = pd.Series(False, index=df.index)
        cac_san = self._cau_hinh.du_lieu["exchanges"]
        for dong in lich_su.itertuples(index=False):
            thieu_moc_ngay = pd.isna(dong.tu_ngay) or pd.isna(dong.den_ngay)
            if thieu_moc_ngay or dong.tu_ngay > dong.den_ngay:
                raise DuLieuError(f"{tep.name}: Khoảng niêm yết không hợp lệ của {dong.ma}")
            san = str(dong.san).strip().upper()
            if san not in cac_san:
                raise DuLieuError(f"{tep.name}: Sàn không hợp lệ của {dong.ma}")

            ma_niem_yet = str(dong.ma).strip().upper()
            cung_ma = df["ma"].eq(ma_niem_yet)
            trong_khoang_niem_yet = df["ngay"].between(dong.tu_ngay, dong.den_ngay)
            dong_khop = cung_ma & trong_khoang_niem_yet

            # Mỗi dòng giá chỉ được khớp với một khoảng niêm yết.
            if (da_gan & dong_khop).any():
                raise DuLieuError(f"{tep.name}: Khoảng niêm yết chồng lấn của {dong.ma}")
            df.loc[dong_khop, "san"] = san
            da_gan = da_gan | dong_khop


def tao_bo_nap(cau_hinh: CauHinh) -> BoNap:
    """Tạo bộ nạp theo cấu hình của dự án.

    Tham so:
        cau_hinh: Cấu hình nguồn, danh sách mã và cấp ICB.

    Tra ve:
        BoNap được tạo từ bộ đọc giá và bộ đọc hồ sơ, ngành.

    Ngoai le:
        DuLieuError: Danh sách mã sai kiểu, đường dẫn nguồn không hợp lệ
        hoặc tệp VNDIRECT nằm ngoài thư mục hồ sơ.
    """
    cac_ma = cau_hinh.du_lieu.get("tickers")
    if not isinstance(cac_ma, list) or not all(isinstance(ma, str) for ma in cac_ma):
        raise DuLieuError("tickers phải là danh sách mã cổ phiếu")
    thu_muc = cau_hinh.duong_dan("raw_profile_dir")
    tep_ho_so = cau_hinh.duong_dan("stocks_profile_file")
    tep_nganh = cau_hinh.duong_dan("industry_profile_file")
    if not tep_ho_so.is_relative_to(thu_muc) or not tep_nganh.is_relative_to(thu_muc):
        raise DuLieuError("Hai tệp VNDIRECT phải nằm trong paths.raw_profile_dir")
    ho_so = NguonHoSo(
        cau_hinh.phan_tich["industry_level"],
        tep_ho_so.relative_to(thu_muc),
        tep_nganh.relative_to(thu_muc),
    )
    return BoNap(NguonGia(cac_ma), ho_so, cau_hinh)


def nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame:
    """Nạp tệp CSV hoặc thư mục dữ liệu thô theo lược đồ đồ án.

    Tham so:
        duong_dan: Đường dẫn bảng CSV có nhãn sàn theo lịch sử hoặc thư mục raw.

    Tra ve:
        Bảng giá đầu vào cho bước làm sạch. Cột san chứa sàn tại ngày giao dịch
        hoặc giá trị thiếu khi chưa xác định được sàn.

    Ngoai le:
        DuLieuError: Không đọc được cấu hình hoặc tệp nguồn, cấu hình sai,
        thiếu cột hoặc dữ liệu nguồn hay lịch sử niêm yết không hợp lệ.
    """
    return tao_bo_nap(CauHinh()).nap(Path(duong_dan))
