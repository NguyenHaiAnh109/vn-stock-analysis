"""Điểm vào dòng lệnh của đồ án phân tích cổ phiếu."""

import argparse
import json
import logging
import sys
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
        "phan-tich | vào=%d dòng giá | B1=%d nhóm | B2=%d năm đủ, %d năm thiếu | "
        "B3=%d ngành, %d mã, %d phiên | phiên loại do thiếu mã=%d | "
        "phương sai danh mục=%.17g | ngành đóng góp âm=%d",
        len(df), len(b1), tom_tat["so_nam_du_du_lieu"], tom_tat["so_nam_thieu_du_lieu"],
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


def _bieu_do(cau_hinh: "CauHinh", tep_bang: tuple[Path, ...], thu_muc_hinh: Path) -> None:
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
        sum(map(len, bang)), len(hinh), dpi, ", ".join(str(tep) for tep in hinh.values()),
    )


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
    if giai_doan not in ("nap", "lam-sach", "phan-tich", "bieu-do"):
        print(f"[loi] {giai_doan}: Giai đoạn chưa triển khai.", file=sys.stderr)
        return 1

    da_mo_nhat_ky = False
    try:
        from src.vn_stock_analysis.cau_hinh import CauHinh
        from src.vn_stock_analysis.nap import tao_bo_nap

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
        if giai_doan == "nap":
            dich = (tep_gia, tep_lich, tep_nhat_ky)
        elif giai_doan == "bieu-do":
            tep_bang = _duong_dan_bang(tep_nhat_ky.parent / "bang")
            thu_muc_hinh = tep_nhat_ky.parent / "hinh"
            dich = (
                tep_nhat_ky,
                thu_muc_hinh / "h1_loi_suat_bien_dong_nganh_san.png",
                thu_muc_hinh / "h2_phan_hoa_theo_nam.png",
                thu_muc_hinh / "h3_dong_gop_phuong_sai_nganh.png",
            )
        else:
            tep_sach = cau_hinh.duong_dan("processed") / "gia_sach_theo_phien.csv"
            tep_thong_ke = thu_muc_trung_gian / "thong_ke_lam_sach.json"
            if giai_doan == "lam-sach":
                dich = (tep_sach, tep_thong_ke, tep_nhat_ky)
            else:
                thu_muc_bang = tep_nhat_ky.parent / "bang"
                tep_bang = _duong_dan_bang(thu_muc_bang)
                tep_tom_tat = thu_muc_trung_gian / "tom_tat_phan_tich.json"
                dich = (*tep_bang, tep_tom_tat, tep_nhat_ky)
        for tep in dich:
            _kiem_tra_dich(tep, goc, nguon_chi_doc)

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

        if giai_doan == "lam-sach":
            _lam_sach(cau_hinh, tep_gia, tep_lich, tep_sach, tep_thong_ke)
            print("[xong] lam-sach")
            return 0

        if giai_doan == "phan-tich":
            _phan_tich(cau_hinh, tep_sach, tep_lich, tep_thong_ke, tep_bang, tep_tom_tat)
            print("[xong] phan-tich")
            return 0

        if giai_doan == "bieu-do":
            _bieu_do(cau_hinh, tep_bang, thu_muc_hinh)
            print("[xong] bieu-do")
            return 0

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
    except Exception as loi:
        if da_mo_nhat_ky:
            logging.error("%s | %s", giai_doan, loi)
        print(f"[loi] {giai_doan}: {loi}", file=sys.stderr)
        return 1

    print("[xong] nap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
