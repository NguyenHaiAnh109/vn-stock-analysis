"""Điểm vào dòng lệnh của đồ án phân tích cổ phiếu."""

import argparse
import json
import logging
import sys
from math import isfinite
from platform import python_version
from time import perf_counter
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

    from src.vn_stock_analysis.cau_hinh import CauHinh


def _kiem_tra_dich(tep: Path, goc: Path, nguon_chi_doc: tuple[Path, ...]) -> None:
    """Kiểm tra tệp và thư mục đích trước khi ghi."""
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    for dich in (tep.parent.resolve(), tep.resolve()):
        if not dich.is_relative_to(goc):
            raise DuLieuError(f"Đường dẫn đầu ra phải nằm trong gốc dự án: {tep}")
        if any(dich.is_relative_to(nguon) for nguon in nguon_chi_doc):
            raise DuLieuError(f"Không được ghi đầu ra vào vùng dữ liệu nguồn: {tep}")


def _lam_sach(
    cau_hinh: "CauHinh", tep_gia: Path, tep_lich: Path, tep_sach: Path, tep_thong_ke: Path,
) -> None:
    """Làm sạch bảng trung gian và kiểm tra ordinal theo lịch đã nạp."""
    from src.vn_stock_analysis.lam_sach import BoLamSach
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    lich = _doc_lich(tep_lich)

    truoc = _doc_csv(tep_gia, dict.fromkeys(("ma", "ngay", "san", "nganh", "phien"), "string"))
    try:
        sau = BoLamSach(cau_hinh).lam_sach(truoc)
    except DuLieuError as loi:
        raise DuLieuError(f"{tep_gia}: {loi}") from loi

    _kiem_tra_phien(sau, lich, tep_gia, tep_lich)

    dem = sau.attrs["thong_ke_lam_sach"]
    thong_ke = {
        "so_dong_tho": len(truoc),
        "so_dong_sach": len(sau),
        "thong_ke_lam_sach": dem,
    }
    tep_sach.parent.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory(dir=tep_sach.parent) as tam_sach,
        TemporaryDirectory(dir=tep_thong_ke.parent) as tam_thong_ke,
    ):
        csv_tam = Path(tam_sach) / tep_sach.name
        json_tam = Path(tam_thong_ke) / tep_thong_ke.name
        sau.to_csv(csv_tam, index=False, encoding="utf-8", date_format="%Y-%m-%d")
        json_tam.write_text(json.dumps(thong_ke, ensure_ascii=False, indent=2) + "\n", "utf-8")
        csv_tam.replace(tep_sach)
        json_tam.replace(tep_thong_ke)

    loai = len(truoc) - len(sau)
    gia_sai = sau.attrs["so_dong_gia_khong_hop_le"]
    trung = dem["ban_ghi_trung"]
    logging.info(
        "lam-sach | vào=%d dòng giá | ra=%d dòng giá | loại=%d | "
        "giá không hợp lệ=%d | khóa/ngày thiếu, sai hoặc ngoài kỳ=%d | bản ghi trùng=%d",
        len(truoc), len(sau), loai, gia_sai, loai - gia_sai - trung, trung,
    )


def _doc_csv(
    tep: Path, kieu: dict[str, str], giai_doan_truoc: str = "nap",
) -> "pd.DataFrame":
    """Đọc CSV, giữ nguyên token danh mục và phiên để kiểm tra."""
    import pandas as pd

    from src.vn_stock_analysis.lop_co_so import DuLieuError

    if not tep.is_file():
        raise DuLieuError(f"Thiếu tệp {tep}. Hãy chạy --giai-doan {giai_doan_truoc} trước.")
    try:
        bang = pd.read_csv(tep, dtype=kieu, keep_default_na=False, na_values=[""])
    except (OSError, ValueError) as loi:
        raise DuLieuError(f"{tep}: {loi}") from loi
    if not isinstance(bang.index, pd.RangeIndex):
        raise DuLieuError(f"{tep}: Số trường trong dòng không khớp với tiêu đề cột")
    return bang


def _doc_lich(tep_lich: Path) -> "pd.DatetimeIndex":
    """Đọc và kiểm tra toàn bộ lịch phiên gốc."""
    import pandas as pd

    from src.vn_stock_analysis.lop_co_so import DuLieuError

    bang_lich = _doc_csv(tep_lich, {"phien": "string", "ngay": "string"})
    if bang_lich.empty or bang_lich.columns.tolist() != ["phien", "ngay"]:
        raise DuLieuError(f"{tep_lich}: Lịch phải có dữ liệu và đúng hai cột phien, ngay")
    if bang_lich["phien"].isna().any() or bang_lich["phien"].tolist() != [
        str(phien) for phien in range(len(bang_lich))
    ]:
        raise DuLieuError(f"{tep_lich}: Cột phien phải là dãy số nguyên liên tục từ 0")

    ngay = bang_lich["ngay"]
    lich = pd.DatetimeIndex(pd.to_datetime(ngay, format="%Y-%m-%d", errors="coerce"))
    if (
        not ngay.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False).all()
        or lich.hasnans
        or not lich.is_unique
        or not lich.is_monotonic_increasing
    ):
        raise DuLieuError(f"{tep_lich}: Cột ngay phải có ngày ISO hợp lệ, duy nhất và tăng dần")
    return lich


def _kiem_tra_phien(
    bang: "pd.DataFrame", lich: "pd.DatetimeIndex", tep_bang: Path, tep_lich: Path,
) -> None:
    """Đối chiếu ngày–phiên trên các dòng giá được dùng."""
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    phien_lich = lich.get_indexer(bang["ngay"])
    sai = (phien_lich < 0) | (phien_lich != bang["phien"].to_numpy())
    if sai.any():
        dong = bang.loc[sai, ["ma", "ngay", "phien"]].iloc[0]
        raise DuLieuError(
            f"{tep_bang}: Cột ngay, phien của mã {dong.ma} ngày {dong.ngay:%Y-%m-%d} "
            f"(phien={dong.phien}) không khớp {tep_lich.name}"
        )


def _phan_tich(
    cau_hinh: "CauHinh", tep_sach: Path, tep_lich: Path, tep_thong_ke: Path,
    tep_bang: tuple[Path, ...], tep_tom_tat: Path,
) -> None:
    """Tính ba bảng từ dữ liệu sạch và tóm tắt trước khi ghi CSV."""
    import pandas as pd

    from src.vn_stock_analysis.lop_co_so import DuLieuError, kiem_tra_cot
    from src.vn_stock_analysis.phan_tich import KHOA_NGANH_SAN_NAM, BoPhanTich, BoRuiRo

    lich = _doc_lich(tep_lich)
    df = _doc_csv(
        tep_sach, {**dict.fromkeys(("ma", "ngay", "san", "nganh"), "string"), "phien": "int64"},
        "lam-sach",
    )
    try:
        kiem_tra_cot(df, {"ma", "ngay", "san", "nganh", "phien", "nam", "gia_dong_cua_dieu_chinh"})
    except DuLieuError as loi:
        raise DuLieuError(f"{tep_sach}: {loi}") from loi

    ngay = df["ngay"]
    df["ngay"] = pd.to_datetime(ngay, format="%Y-%m-%d", errors="coerce")
    if df["ngay"].isna().any() or not ngay.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False).all():
        raise DuLieuError(f"{tep_sach}: Cột ngay phải chứa ngày ISO hợp lệ")
    _kiem_tra_phien(df, lich, tep_sach, tep_lich)

    if not tep_thong_ke.is_file():
        raise DuLieuError(f"Thiếu tệp {tep_thong_ke}. Hãy chạy --giai-doan lam-sach trước.")
    try:
        thong_ke = json.loads(tep_thong_ke.read_text(encoding="utf-8"))
    except (OSError, ValueError) as loi:
        raise DuLieuError(f"{tep_thong_ke}: {loi}") from loi
    so_dong = thong_ke.get("so_dong_sach") if isinstance(thong_ke, dict) else None
    if type(so_dong) is not int or so_dong < 0:
        raise DuLieuError(f"{tep_thong_ke}: so_dong_sach phải là số nguyên không âm")
    if so_dong != len(df):
        raise DuLieuError(
            f"{tep_sach}: Có {len(df)} dòng, không khớp so_dong_sach={so_dong} "
            f"trong {tep_thong_ke.name}"
        )

    try:
        bo_phan_tich = BoPhanTich(cau_hinh, lich_phien=lich)
        b1 = bo_phan_tich.tong_hop(df, KHOA_NGANH_SAN_NAM)
        b2 = bo_phan_tich.phan_hoa(df)
        b3 = BoRuiRo(cau_hinh).tinh_theo_san_xac_minh(df)
        tom_tat = bo_phan_tich.tra_loi_cau_hoi(df) | BoRuiRo.tom_tat(b3)
    except DuLieuError as loi:
        raise DuLieuError(f"{tep_sach}: {loi}") from loi

    try:
        noi_dung = json.dumps(tom_tat, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    except (TypeError, ValueError) as loi:
        raise DuLieuError(f"{tep_tom_tat}: {loi}") from loi

    thu_muc_bang = tep_bang[0].parent
    thu_muc_bang.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory(dir=thu_muc_bang) as tam_bang,
        TemporaryDirectory(dir=tep_tom_tat.parent) as tam_tom_tat,
    ):
        for bang, tep in zip((b1, b2, b3), tep_bang, strict=True):
            bang.to_csv(Path(tam_bang) / tep.name, index=False, encoding="utf-8")
        json_tam = Path(tam_tom_tat) / tep_tom_tat.name
        json_tam.write_text(noi_dung, encoding="utf-8")
        for tep in tep_bang:
            (Path(tam_bang) / tep.name).replace(tep)
        json_tam.replace(tep_tom_tat)

    logging.info(
        "phan-tich | vào=%d dòng giá | ra=%d dòng bảng | B1=%d nhóm | B2=%d năm đủ, %d năm thiếu | "
        "B3=%d ngành, %d mã, %d phiên | phiên loại do thiếu mã=%d | "
        "phương sai danh mục=%.17g | ngành đóng góp âm=%d",
        len(df), len(b1) + len(b2) + len(b3), len(b1), tom_tat["so_nam_du_du_lieu"], tom_tat["so_nam_thieu_du_lieu"],
        len(b3), b3.attrs["so_ma_danh_muc"], b3.attrs["so_phien"],
        b3.attrs["so_phien_bi_loai_thieu_ma"], b3.attrs["phuong_sai_danh_muc"],
        tom_tat["so_nganh_dong_gop_am"],
    )



def _duong_dan_bang(thu_muc_bang: Path) -> tuple[Path, ...]:
    """Trả đường dẫn các bảng theo thứ tự B1, B2 và B3."""
    tep_bang = tuple(thu_muc_bang / ten for ten in (
        "b1_nganh_san_nam.csv", "b2_phan_hoa_theo_nam.csv",
        "b3_dong_gop_phuong_sai_nganh.csv",
    ))
    return tep_bang


def _bieu_do(cau_hinh: "CauHinh", tep_bang: tuple[Path, ...], thu_muc_hinh: Path) -> tuple[Path, ...]:
    """Vẽ ba biểu đồ từ các bảng kết quả đã lưu."""
    from src.vn_stock_analysis.bieu_do import ve_tat_ca_bieu_do
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    dpi = cau_hinh.phan_tich.get("figure_dpi", 200)
    if type(dpi) is not int or dpi < 150:
        raise DuLieuError("analysis.figure_dpi phải là số nguyên từ 150 trở lên")

    bang = [
        _doc_csv(tep, dict.fromkeys(("nganh", "san", "trang_thai"), "string"), "phan-tich")
        for tep in tep_bang
    ]
    try:
        hinh = ve_tat_ca_bieu_do(*bang, thu_muc_ra=thu_muc_hinh, dpi=dpi)
    except DuLieuError as loi:
        ten_bang = ", ".join(str(tep) for tep in tep_bang)
        raise DuLieuError(f"{ten_bang}: {loi}") from loi

    logging.info(
        "bieu-do | vào=%d dòng bảng | ra=%d PNG | loại=0 dòng bảng đầu vào | DPI=%d | %s",
        sum(map(len, bang)), len(hinh), dpi, ", ".join(tep.relative_to(cau_hinh.goc).as_posix() for tep in hinh.values()),
    )

    return tuple(hinh.values())


def _nap(cau_hinh: "CauHinh", raw: Path, tep_gia: Path, tep_lich: Path) -> None:
    from src.vn_stock_analysis.nap import tao_bo_nap

    thu_muc_trung_gian = tep_gia.parent
    bang_gia, lich_phien = tao_bo_nap(cau_hinh).nap_kem_lich(raw)
    bang_lich = lich_phien.to_frame(index=False, name="ngay")
    bang_lich.insert(0, "phien", range(len(bang_lich)))

    thu_muc_trung_gian.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=thu_muc_trung_gian) as thu_muc_tam:
        tam = Path(thu_muc_tam)
        for bang, tep in ((bang_gia, tep_gia), (bang_lich, tep_lich)):
            bang.to_csv(tam / tep.name, index=False, encoding="utf-8", date_format="%Y-%m-%d")
        for tep in (tep_gia, tep_lich):
            (tam / tep.name).replace(tep)

    logging.info(
        "nap | vào=%d dòng giá | ra=%d dòng giá | loại=0 | "
        "giữ mọi dòng giá khi ghép | lịch=%d phiên",
        len(bang_gia), len(bang_gia), len(bang_lich),
    )


def _doc_json(tep: Path) -> dict:
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    def khong_hop_le(hang_so: str) -> None:
        raise DuLieuError(f"{tep}: Giá trị JSON không hợp lệ: {hang_so}")

    try:
        du_lieu = json.loads(tep.read_text(encoding="utf-8"), parse_constant=khong_hop_le)
    except (OSError, ValueError) as loi:
        raise DuLieuError(f"{tep}: {loi}") from loi
    if not isinstance(du_lieu, dict):
        raise DuLieuError(f"{tep}: Cần một đối tượng JSON")
    return du_lieu


def _ghi_tom_tat(
    cau_hinh: "CauHinh", tep_thong_ke: Path, tep_phan_tich: Path,
    hinh: tuple[Path, ...], bang: tuple[Path, ...], tep_cuoi: Path, bat_dau: float,
) -> None:
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    def duong_dan(tep: Path) -> str:
        tep_goc = tep.resolve()
        if not tep_goc.exists() or not tep_goc.is_relative_to(cau_hinh.goc):
            raise DuLieuError(f"Thiếu tệp hoặc đường dẫn nằm ngoài gốc dự án: {tep}")
        return tep_goc.relative_to(cau_hinh.goc).as_posix()

    phan_tich = cau_hinh.phan_tich
    nhom, thanh_vien, cau_hoi, seed = (
        phan_tich.get(khoa) for khoa in ("group", "members", "question", "seed")
    )
    if not isinstance(nhom, str) or not nhom.strip():
        raise DuLieuError("analysis.group phải là chuỗi có nội dung")
    if (not isinstance(thanh_vien, list) or not thanh_vien
            or any(not isinstance(ma, str) or not ma.isdecimal() for ma in thanh_vien)
            or len(thanh_vien) != len(set(thanh_vien))):
        raise DuLieuError("analysis.members phải chứa danh sách MSSV dạng chuỗi, không trùng")
    if not isinstance(cau_hoi, str) or not cau_hoi.strip() or type(seed) is not int:
        raise DuLieuError("Cần analysis.question có nội dung và analysis.seed là số nguyên")

    nguon = [
        {"ten": ten, "loai": loai, "duong_dan": duong_dan(cau_hinh.duong_dan(khoa))}
        for khoa, ten, loai in (
            ("raw_stock_dir", "Bộ tệp giá cổ phiếu", "json"),
            ("stocks_profile_file", "Hồ sơ doanh nghiệp", "json"),
            ("industry_profile_file", "Phân ngành doanh nghiệp", "json"),
            ("listing_history", "Lịch sử niêm yết", "csv"),
        )
    ]
    for chi_so in cau_hinh.du_lieu["indices"]:
        ma = chi_so["code"]
        tep = cau_hinh.duong_dan("raw_index_dir") / f"{ma}.json"
        if tep.is_file():
            nguon.append({"ten": f"Lịch từ chỉ số {ma}", "loai": "json",
                          "duong_dan": duong_dan(tep)})

    thong_ke = _doc_json(tep_thong_ke)
    truoc, sau, dem = (
        thong_ke.get(khoa) for khoa in ("so_dong_tho", "so_dong_sach", "thong_ke_lam_sach")
    )
    if type(truoc) is not int or type(sau) is not int or not 0 <= sau <= truoc:
        raise DuLieuError(f"{tep_thong_ke}: Số dòng thô hoặc sạch không hợp lệ")
    khoa_dem = {"gia_tri_thieu", "ban_ghi_trung", "kieu_sai", "danh_muc_chuan_hoa"}
    if (not isinstance(dem, dict) or dem.keys() != khoa_dem
            or any(type(so) is not int or so < 0 for so in dem.values())):
        raise DuLieuError(f"{tep_thong_ke}: Bốn bộ đếm làm sạch không hợp lệ")

    ket_qua = _doc_json(tep_phan_tich)
    if len(ket_qua) < 3:
        raise DuLieuError(f"{tep_phan_tich}: Cần tối thiểu ba chỉ tiêu")
    for khoa, gia_tri in ket_qua.items():
        if gia_tri is None:
            ket_qua[khoa] = "Không xác định"
        elif type(gia_tri) is float and not isfinite(gia_tri):
            raise DuLieuError(f"{tep_phan_tich}: Chỉ tiêu {khoa} không hữu hạn")
        elif type(gia_tri) not in (int, float, str):
            raise DuLieuError(f"{tep_phan_tich}: Chỉ tiêu {khoa} phải là số hoặc chuỗi")

    tom_tat = {
        "nhom": nhom, "thanh_vien": thanh_vien, "cau_hoi": cau_hoi, "nguon_du_lieu": nguon,
        "so_dong_tho": truoc, "so_dong_sach": sau, "thong_ke_lam_sach": dem,
        "ket_qua": ket_qua, "hinh": [duong_dan(tep) for tep in hinh],
        "bang": [duong_dan(tep) for tep in bang], "seed": seed,
        "phien_ban_python": python_version(), "thoi_gian_chay_giay": perf_counter() - bat_dau,
    }
    noi_dung = json.dumps(tom_tat, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    with TemporaryDirectory(dir=tep_cuoi.parent) as tam:
        tep_tam = Path(tam) / tep_cuoi.name
        tep_tam.write_text(noi_dung, encoding="utf-8")
        tep_tam.replace(tep_cuoi)


def main() -> int:
    """Chạy giai đoạn đã chọn và trả mã thoát cho hệ điều hành."""
    bo_tham_so = argparse.ArgumentParser(description="Phân tích cổ phiếu HOSE–HNX")
    bo_tham_so.add_argument(
        "--giai-doan",
        choices=("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca"),
        default="tat-ca",
    )
    bo_tham_so.add_argument("--cau-hinh", default="cau_hinh.yaml")
    tham_so = bo_tham_so.parse_args()

    giai_doan = tham_so.giai_doan
    bat_dau = perf_counter()

    da_mo_nhat_ky = False
    try:
        from src.vn_stock_analysis.cau_hinh import CauHinh
        from src.vn_stock_analysis.lop_co_so import DuLieuError

        cau_hinh = CauHinh(tham_so.cau_hinh)
        goc = cau_hinh.goc.resolve()
        raw = cau_hinh.duong_dan("raw_dir")
        lich_su = cau_hinh.duong_dan("listing_history").resolve()
        nguon_chi_doc = (
            (goc / "data" / "raw").resolve(),
            (goc / "data" / "external").resolve(),
            raw.resolve(),
            lich_su,
        )
        if lich_su.parent != goc:
            nguon_chi_doc += (lich_su.parent,)

        thu_muc_trung_gian = cau_hinh.duong_dan("interim")
        tep_gia = thu_muc_trung_gian / "gia_da_ghep.csv"
        tep_lich = thu_muc_trung_gian / "lich_phien.csv"
        tep_nhat_ky = cau_hinh.duong_dan("results") / "nhat_ky.log"
        tep_bang = _duong_dan_bang(tep_nhat_ky.parent / "bang")
        thu_muc_hinh = tep_nhat_ky.parent / "hinh"

        def chay_nap():
            _nap(cau_hinh, raw, tep_gia, tep_lich)

        def chay_bieu_do():
            return _bieu_do(cau_hinh, tep_bang, thu_muc_hinh)

        cac_buoc = {"nap": chay_nap, "bieu-do": chay_bieu_do}
        dich_theo_buoc = {
            "nap": (tep_gia, tep_lich),
            "bieu-do": tuple(
                thu_muc_hinh / ten for ten in (
                    "h1_loi_suat_bien_dong_nganh_san.png",
                    "h2_phan_hoa_theo_nam.png",
                    "h3_dong_gop_phuong_sai_nganh.png",
                )
            ),
        }
        if giai_doan in ("lam-sach", "phan-tich", "tat-ca"):
            tep_sach = cau_hinh.duong_dan("processed") / "gia_sach_theo_phien.csv"
            tep_thong_ke = thu_muc_trung_gian / "thong_ke_lam_sach.json"
            tep_tom_tat = thu_muc_trung_gian / "tom_tat_phan_tich.json"
            cac_buoc["lam-sach"] = lambda: _lam_sach(
                cau_hinh, tep_gia, tep_lich, tep_sach, tep_thong_ke
            )
            cac_buoc["phan-tich"] = lambda: _phan_tich(
                cau_hinh, tep_sach, tep_lich, tep_thong_ke, tep_bang, tep_tom_tat
            )
            dich_theo_buoc.update({
                "lam-sach": (tep_sach, tep_thong_ke),
                "phan-tich": (*tep_bang, tep_tom_tat),
            })
        tat_ca = giai_doan == "tat-ca"
        thu_tu = ("nap", "lam-sach", "phan-tich", "bieu-do") if tat_ca else (giai_doan,)
        tep_cuoi = tep_nhat_ky.parent / "tom_tat.json"
        dich = [tep_nhat_ky, *(tep for buoc in thu_tu for tep in dich_theo_buoc[buoc])]
        if tat_ca:
            dich.append(tep_cuoi)
        for tep in dich:
            _kiem_tra_dich(tep, goc, nguon_chi_doc)
            if tep.exists() and not tep.is_file():
                raise DuLieuError(f"Đích phải là tệp: {tep}")
            for cha in tep.parents:
                if cha.exists() and not cha.is_dir():
                    raise DuLieuError(f"Thư mục đích không hợp lệ: {cha}")
        if len({tep.resolve() for tep in dich}) != len(dich):
            raise DuLieuError("Các đường dẫn đầu ra phải khác nhau")

        tep_nhat_ky.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=tep_nhat_ky,
            encoding="utf-8",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            force=True,
        )
        da_mo_nhat_ky = True
        logging.info("Bắt đầu %s | cấu hình=%s", giai_doan, tham_so.cau_hinh)

        if tat_ca:
            tep_cuoi.unlink(missing_ok=True)
        for giai_doan in thu_tu:
            if tat_ca:
                logging.info("Bắt đầu %s", giai_doan)
            san_pham = cac_buoc[giai_doan]()
            print(f"[xong] {giai_doan}")
        if tat_ca:
            giai_doan = "tat-ca"
            _ghi_tom_tat(cau_hinh, tep_thong_ke, tep_tom_tat, san_pham, tep_bang, tep_cuoi, bat_dau)
            logging.info("tat-ca | thời gian=%.3f giây | seed=%d | %s",
                         perf_counter() - bat_dau, cau_hinh.phan_tich["seed"],
                         tep_cuoi.relative_to(goc).as_posix())
        return 0
    except Exception as loi:
        if da_mo_nhat_ky:
            logging.error("%s | %s", giai_doan, loi)
        print(f"[loi] {giai_doan}: {loi}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
