"""Chạy từng giai đoạn hoặc toàn bộ đồ án từ dữ liệu đã lưu."""

import argparse
import json
import logging
import sys
from pathlib import Path
from platform import python_version
from tempfile import TemporaryDirectory
from time import perf_counter

import pandas as pd

from src.vn_stock_analysis.bieu_do import ve_tat_ca_bieu_do
from src.vn_stock_analysis.cau_hinh import CauHinh
from src.vn_stock_analysis.lam_sach import BoLamSach
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.nap import tao_bo_nap
from src.vn_stock_analysis.phan_tich import KHOA_NGANH_SAN_NAM, BoPhanTich, BoRuiRo

TEN_BANG = (
    "b1_nganh_san_nam.csv",
    "b2_phan_hoa_theo_nam.csv",
    "b3_dong_gop_phuong_sai_nganh.csv",
)


def _ghi_csv(bang: pd.DataFrame, tep: Path) -> None:
    tep.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=tep.parent) as thu_muc:
        tep_tam = Path(thu_muc) / tep.name
        bang.to_csv(tep_tam, index=False, encoding="utf-8")
        tep_tam.replace(tep)


def _ghi_json(du_lieu: dict[str, object], tep: Path) -> None:
    noi_dung = json.dumps(du_lieu, ensure_ascii=False, indent=2, allow_nan=False)
    tep.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=tep.parent) as thu_muc:
        tep_tam = Path(thu_muc) / tep.name
        tep_tam.write_text(noi_dung + "\n", encoding="utf-8")
        tep_tam.replace(tep)


def _kiem_tra_tep(tep: Path, giai_doan_truoc: str) -> None:
    if not tep.is_file():
        raise DuLieuError(f"Thiếu tệp {tep}. Hãy chạy --giai-doan {giai_doan_truoc} trước.")


def _doc_csv(tep: Path, giai_doan_truoc: str) -> pd.DataFrame:
    _kiem_tra_tep(tep, giai_doan_truoc)
    try:
        return pd.read_csv(tep)
    except (OSError, ValueError) as loi:
        raise DuLieuError(f"Không đọc được tệp {tep}: {loi}") from loi


def _doc_json(tep: Path, giai_doan_truoc: str) -> dict[str, object]:
    _kiem_tra_tep(tep, giai_doan_truoc)
    try:
        du_lieu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError) as loi:
        raise DuLieuError(f"Không đọc được tệp {tep}: {loi}") from loi
    if not isinstance(du_lieu, dict):
        raise DuLieuError(f"Tệp {tep} phải chứa một đối tượng JSON.")
    return du_lieu


def _nap(cau_hinh: CauHinh) -> None:
    bang = tao_bo_nap(cau_hinh).nap(cau_hinh.duong_dan("raw_dir"))
    tep_ra = cau_hinh.duong_dan("interim") / "gia_da_ghep.csv"
    _ghi_csv(bang, tep_ra)
    logging.info("nap | vào=%d | ra=%d | loại=0 | giữ mọi dòng giá khi ghép", len(bang), len(bang))


def _lam_sach(cau_hinh: CauHinh) -> None:
    thu_muc_trung_gian = cau_hinh.duong_dan("interim")
    truoc = _doc_csv(thu_muc_trung_gian / "gia_da_ghep.csv", "nap")
    sau = BoLamSach(cau_hinh).lam_sach(truoc)
    thong_ke = sau.attrs["thong_ke_lam_sach"]

    tep_ra = cau_hinh.duong_dan("processed") / "gia_sach_theo_phien.csv"
    _ghi_csv(sau, tep_ra)
    so_lieu = {
        "so_dong_tho": len(truoc),
        "so_dong_sach": len(sau),
        "thong_ke_lam_sach": thong_ke,
    }
    _ghi_json(so_lieu, thu_muc_trung_gian / "thong_ke_lam_sach.json")
    logging.info("lam-sach | vào=%d | ra=%d | loại=%d", len(truoc), len(sau), len(truoc) - len(sau))
    logging.info(
        "Lý do loại: giá không hợp lệ=%d; bản ghi trùng=%d; còn lại do khóa hoặc ngày",
        sau.attrs["so_dong_gia_khong_hop_le"], thong_ke["ban_ghi_trung"],
    )


def _nguon_du_lieu(cau_hinh: CauHinh) -> list[dict[str, str]]:
    cac_nguon = [
        ("Giá cổ phiếu SSI", "json", "raw_stock_dir"),
        ("Hồ sơ doanh nghiệp VNDIRECT", "json", "stocks_profile_file"),
        ("Phân ngành ICB VNDIRECT", "json", "industry_profile_file"),
        ("Chuỗi chỉ số SSI", "json", "raw_index_dir"),
        ("Lịch sử niêm yết", "csv", "listing_history"),
    ]
    nguon_du_lieu = []
    for ten, loai, khoa in cac_nguon:
        duong_dan = cau_hinh.duong_dan(khoa).relative_to(cau_hinh.goc).as_posix()
        nguon_du_lieu.append({"ten": ten, "loai": loai, "duong_dan": duong_dan})
    return nguon_du_lieu


def _phan_tich(cau_hinh: CauHinh) -> dict[str, object]:
    tep_gia = cau_hinh.duong_dan("processed") / "gia_sach_theo_phien.csv"
    gia = _doc_csv(tep_gia, "lam-sach")
    tep_thong_ke = cau_hinh.duong_dan("interim") / "thong_ke_lam_sach.json"
    thong_ke = _doc_json(tep_thong_ke, "lam-sach")

    bo_phan_tich = BoPhanTich(cau_hinh)
    bo_rui_ro = BoRuiRo(cau_hinh)
    b1 = bo_phan_tich.tong_hop(gia, KHOA_NGANH_SAN_NAM)
    b2 = bo_phan_tich.phan_hoa(gia)
    b3 = bo_rui_ro.tinh_theo_san_xac_minh(gia)
    ket_qua = bo_phan_tich.tra_loi_cau_hoi(gia)
    ket_qua.update(bo_rui_ro.tom_tat(b3))
    if b3["dong_gop_pct"].isna().all():
        ket_qua["tong_dong_gop_pct"] = "Không xác định"

    thu_muc_bang = cau_hinh.duong_dan("results") / "bang"
    duong_dan_bang = []
    for ten, bang in zip(TEN_BANG, (b1, b2, b3)):
        tep = thu_muc_bang / ten
        _ghi_csv(bang, tep)
        duong_dan_bang.append(tep.relative_to(cau_hinh.goc).as_posix())

    so_dong_tong_hop = len(b1) + len(b2) + len(b3)
    logging.info("phan-tich | vào=%d dòng giá | ra=%d dòng tổng hợp", len(gia), so_dong_tong_hop)
    logging.info(
        "Loại khỏi so sánh sàn: %d mã–năm thiếu hoặc có nhiều sàn, %d mã–năm chưa xác minh",
        ket_qua["so_ma_nam_khong_gan_duoc_mot_san"], ket_qua["so_ma_nam_gan_san_chua_xac_minh"],
    )
    return {
        "nhom": cau_hinh.phan_tich["group"],
        "thanh_vien": cau_hinh.phan_tich["members"],
        "cau_hoi": cau_hinh.phan_tich["question"],
        "nguon_du_lieu": _nguon_du_lieu(cau_hinh),
        "so_dong_tho": thong_ke["so_dong_tho"],
        "so_dong_sach": len(gia),
        "thong_ke_lam_sach": thong_ke["thong_ke_lam_sach"],
        "ket_qua": ket_qua,
        "hinh": [],
        "bang": duong_dan_bang,
        "seed": cau_hinh.phan_tich["seed"],
        "phien_ban_python": python_version(),
    }


def _bieu_do(cau_hinh: CauHinh) -> dict[str, object]:
    thu_muc_ket_qua = cau_hinh.duong_dan("results")
    tom_tat = _doc_json(thu_muc_ket_qua / "tom_tat.json", "phan-tich")
    thu_muc_bang = thu_muc_ket_qua / "bang"
    b1, b2, b3 = [_doc_csv(thu_muc_bang / ten, "phan-tich") for ten in TEN_BANG]
    dpi = cau_hinh.phan_tich["figure_dpi"]
    if type(dpi) is not int or dpi < 150:
        raise DuLieuError("analysis.figure_dpi phải là số nguyên từ 150 trở lên")

    cac_hinh = ve_tat_ca_bieu_do(b1, b2, b3, thu_muc_ket_qua / "hinh", dpi=dpi)
    tom_tat["hinh"] = [tep.relative_to(cau_hinh.goc).as_posix() for tep in cac_hinh.values()]
    so_dong_tong_hop = len(b1) + len(b2) + len(b3)
    logging.info(
        "bieu-do | vào=%d dòng tổng hợp | ra=%d PNG | loại=0 bảng", so_dong_tong_hop, len(cac_hinh),
    )
    return tom_tat


def main() -> int:
    """Chạy toàn bộ mặc định hoặc chỉ chạy giai đoạn được chọn."""
    cac_giai_doan = {
        "nap": _nap,
        "lam-sach": _lam_sach,
        "phan-tich": _phan_tich,
        "bieu-do": _bieu_do,
    }
    thu_tu_chay = list(cac_giai_doan)

    bo_tham_so = argparse.ArgumentParser(description="Chạy đồ án phân tích cổ phiếu HOSE–HNX")
    bo_tham_so.add_argument(
        "--giai-doan",
        choices=thu_tu_chay + ["tat-ca"],
        default="tat-ca",
        help="Giai đoạn cần chạy (mặc định: tat-ca)",
    )
    bo_tham_so.add_argument(
        "--cau-hinh", default="cau_hinh.yaml",
        help="Tệp cấu hình (mặc định: cau_hinh.yaml)",
    )
    tham_so = bo_tham_so.parse_args()

    chay_tat_ca = tham_so.giai_doan == "tat-ca"
    if chay_tat_ca:
        cac_buoc_can_chay = thu_tu_chay
    else:
        cac_buoc_can_chay = [tham_so.giai_doan]

    bat_dau = perf_counter()
    buoc_dang_chay = tham_so.giai_doan
    da_mo_nhat_ky = False
    try:
        cau_hinh = CauHinh(tham_so.cau_hinh)
        thu_muc_raw = cau_hinh.duong_dan("raw_dir").resolve()
        for khoa in ("interim", "processed", "results"):
            if cau_hinh.duong_dan(khoa).resolve().is_relative_to(thu_muc_raw):
                raise DuLieuError(f"paths.{khoa} phải nằm bên ngoài thư mục dữ liệu thô")

        thu_muc_ket_qua = cau_hinh.duong_dan("results")
        thu_muc_ket_qua.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=thu_muc_ket_qua / "nhat_ky.log",
            filemode="w" if chay_tat_ca else "a",
            encoding="utf-8",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            force=True,
        )
        da_mo_nhat_ky = True
        for buoc_dang_chay in cac_buoc_can_chay:
            logging.info("Bắt đầu %s", buoc_dang_chay)
            chay_buoc = cac_giai_doan[buoc_dang_chay]
            tom_tat = chay_buoc(cau_hinh)
            if tom_tat is not None:
                tom_tat["thoi_gian_chay_giay"] = round(perf_counter() - bat_dau, 3)
                _ghi_json(tom_tat, thu_muc_ket_qua / "tom_tat.json")
            print(f"[xong] {buoc_dang_chay}")
    except Exception as loi:
        if da_mo_nhat_ky:
            logging.error("%s | %s", buoc_dang_chay, loi)
        print(f"[loi] {buoc_dang_chay}: {loi}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
