"""Đọc nguồn và xuất lịch sử niêm yết vào data/external."""

import argparse
import csv
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collect_listing_history.config import BO_DEM, CAU_HINH, GOC, LICH_SU, NGUON_CONG_BO, LoiDuLieu
from collect_listing_history.draft import thu_thap
from collect_listing_history.listing_history import (
    doi_chieu_processed,
    kiem_tra_lich_su,
    tao_lich_su_tu_cong_bo,
)


def main() -> int:
    """Chạy lệnh thu thập nháp hoặc kiểm tra bảng lịch sử đã được rà soát."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Chạy không kèm lệnh để xuất bảng từ danh sách nguồn mặc định.",
    )
    lenh = parser.add_subparsers(dest="lenh", required=True)
    tai = lenh.add_parser("collect", help="Đọc CSV ma,url và xuất các mốc cần xác nhận")
    tai.add_argument("--sources", dest="nguon", type=Path, required=True, help="CSV có hai cột ma,url")
    tai.add_argument("--draft", dest="ban_nhap", type=Path, required=True, help="Đường dẫn CSV mới để xuất")
    tai.add_argument("--cache-dir", dest="bo_dem", type=Path, default=BO_DEM, help="Thư mục lưu bộ đệm JSON")
    tai.add_argument(
        "--config", dest="cau_hinh", type=Path, default=CAU_HINH,
        help="YAML chứa kỳ thu thập và đường dẫn raw"
    )
    tai.add_argument("--offline", action="store_true", help="Chỉ đọc nguồn đã có trong bộ đệm")
    kiem_tra = lenh.add_parser("validate", help="Kiểm tra bảng lịch sử trước khi chạy phân tích")
    kiem_tra.add_argument("--history", dest="lich_su", type=Path, default=LICH_SU, help="Bảng lịch sử cần kiểm tra")
    doi_chieu = lenh.add_parser("compare-processed", help="Xuất mọi mã và phiên từ hai CSV local")
    doi_chieu.add_argument("--processed", type=Path, default=GOC / "data/processed")
    doi_chieu.add_argument("--history", dest="lich_su", type=Path, default=LICH_SU)
    doi_chieu.add_argument("--output", dest="dau_ra", type=Path, required=True, help="Tệp đối chiếu mới")
    xuat = lenh.add_parser(
        "export-history", aliases=["export-verified"],
        help="Xuất lịch sử có nguồn vào data/external/lich_su_niem_yet.csv",
    )
    xuat.add_argument("--processed", type=Path, default=GOC / "data/processed")
    xuat.add_argument(
        "--sources", type=Path, default=NGUON_CONG_BO, help="Danh sách nguồn CSV có hai cột ma,url",
    )
    xuat.add_argument("--cache-dir", type=Path, default=BO_DEM, help="Thư mục lưu bộ đệm JSON")
    xuat.add_argument("--offline", action="store_true", help="Đọc tài liệu công bố đã tải")
    xuat.add_argument("--output", dest="dau_ra", type=Path, default=LICH_SU)
    xuat.add_argument("--overwrite", dest="ghi_de", action="store_true", help="Thay tệp sau khi kiểm tra dữ liệu")
    xuat.add_argument("--require-full-coverage", dest="yeu_cau_du_phien", action="store_true",
                      help="Chỉ xuất khi mọi phiên có nguồn")
    doi_so = sys.argv[1:]
    if not doi_so or (doi_so[0].startswith("-") and doi_so[0] not in {"-h", "--help"}):
        doi_so = ["export-history", *doi_so]
    args = parser.parse_args(doi_so)
    la_lenh_xuat = args.lenh in {"export-history", "export-verified"}
    try:
        if args.lenh == "collect":
            if args.ban_nhap.resolve() == LICH_SU.resolve():
                raise LoiDuLieu("Hãy chọn đường dẫn cho bảng nháp khác với bảng lịch sử chính")
            return thu_thap(
                args.nguon, args.ban_nhap, args.bo_dem, args.offline, cau_hinh=args.cau_hinh
            )
        if la_lenh_xuat:
            if args.dau_ra.name != LICH_SU.name:
                raise LoiDuLieu(f"Tệp đầu ra phải có tên {LICH_SU.name}")
            tao_lich_su_tu_cong_bo(
                args.sources, args.processed, args.cache_dir, args.dau_ra,
                offline=args.offline, ghi_de=args.ghi_de,
                yeu_cau_du_phien=args.yeu_cau_du_phien or args.lenh == "export-verified",
            )
            print("Tạo thành công bảng lịch sử niêm yết")
        elif args.lenh == "compare-processed":
            if args.dau_ra.resolve() in {LICH_SU.resolve(), args.lich_su.resolve()}:
                raise LoiDuLieu("Bảng đối chiếu phải khác với bảng lịch sử niêm yết")
            doi_chieu_processed(args.processed, args.lich_su, args.dau_ra)
        else:
            kiem_tra_lich_su(args.lich_su)
    except (OSError, ValueError, csv.Error) as loi:
        if la_lenh_xuat:
            print(f"Không thể xuất bảng lịch sử niêm yết: {loi}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
