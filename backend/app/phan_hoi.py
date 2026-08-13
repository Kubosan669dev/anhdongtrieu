"""
Ghi lại phản hồi đúng/sai của người dùng trên từng cảnh báo.

Vì sao làm việc này ngay từ bây giờ, dù chưa có ý định huấn luyện mô hình:

  1. Chỉnh bộ quy tắc cho sát thực tế. Cảnh báo nào bị bấm "báo nhầm" nhiều
     lần thì quy tắc đó cần nới hoặc bỏ. Đây là giá trị dùng được ngay.
  2. Thống kê cho lãnh đạo: bộ phận nào hay mắc lỗi gì, để tập huấn đúng chỗ.
  3. Giữ cửa mở. Nếu sau này phường muốn bổ sung phần nhận xét hành văn bằng
     một mô hình nhỏ chạy nội bộ, dữ liệu đã có sẵn. Không ghi từ đầu thì lúc
     đó phải chờ lại vài tháng.

Lưu dưới dạng JSONL — mỗi dòng một bản ghi, ghi thêm vào cuối file. Chọn cách
này thay vì cơ sở dữ liệu để giai đoạn đầu không phụ thuộc PostgreSQL, và để
người quản trị mở bằng bất kỳ công cụ nào cũng đọc được.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

_khoa_ghi = threading.Lock()


def thu_muc_du_lieu() -> Path:
    duong_dan = os.environ.get("TROLYVB_THU_MUC_DU_LIEU")
    if duong_dan:
        return Path(duong_dan)
    trong_docker = Path("/srv/data")
    if trong_docker.exists():
        return trong_docker
    return Path(__file__).resolve().parents[2] / "data"


def duong_dan_nhat_ky() -> Path:
    thu_muc = thu_muc_du_lieu() / "phan-hoi"
    thu_muc.mkdir(parents=True, exist_ok=True)
    thang = datetime.now().strftime("%Y-%m")
    return thu_muc / f"phan-hoi-{thang}.jsonl"


class PhanHoi(BaseModel):
    """Một lượt bấm đúng/sai của người dùng trên một cảnh báo."""

    ma_phien: str = Field(description="Mã lượt kiểm tra, lấy từ báo cáo")
    ma_loi: str = Field(description="Mã lỗi, ví dụ A.co_chu.tieu_ngu")
    dung: bool = Field(description="True nếu cảnh báo đúng, False nếu báo nhầm")

    muc_do: str | None = None
    tieu_de: str | None = None
    trich_doan: str | None = Field(
        default=None,
        description=(
            "Đoạn chữ có vấn đề. Đây chính là phần có giá trị nhất về sau — "
            "cặp 'chỗ này bị báo lỗi' và 'người dùng nói đúng hay sai'."
        ),
    )
    ghi_chu: str | None = Field(
        default=None, description="Người dùng giải thích thêm nếu muốn"
    )


class KetQuaGhiPhanHoi(BaseModel):
    thanh_cong: bool
    thong_bao: str
    tong_ban_ghi_thang_nay: int = 0


def ghi_phan_hoi(phan_hoi: PhanHoi) -> KetQuaGhiPhanHoi:
    ban_ghi = phan_hoi.model_dump()
    ban_ghi["thoi_diem"] = datetime.now().isoformat(timespec="seconds")

    duong_dan = duong_dan_nhat_ky()
    with _khoa_ghi:
        with duong_dan.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")
        so_dong = sum(1 for _ in duong_dan.open(encoding="utf-8"))

    return KetQuaGhiPhanHoi(
        thanh_cong=True,
        thong_bao=(
            "Đã ghi nhận phản hồi. Cảm ơn anh/chị — "
            "phản hồi này giúp hệ thống bớt báo nhầm."
        ),
        tong_ban_ghi_thang_nay=so_dong,
    )


class ThongKePhanHoi(BaseModel):
    thang: str
    tong_so: int = 0
    so_dung: int = 0
    so_bao_nham: int = 0
    theo_ma_loi: dict[str, dict[str, int]] = Field(default_factory=dict)
    cac_quy_tac_hay_bao_nham: list[dict] = Field(default_factory=list)


def doc_thong_ke() -> ThongKePhanHoi:
    """
    Tổng hợp phản hồi trong tháng, xếp các quy tắc hay báo nhầm lên đầu —
    đó là danh sách việc cần chỉnh trong file cấu hình.
    """
    duong_dan = duong_dan_nhat_ky()
    tk = ThongKePhanHoi(thang=datetime.now().strftime("%m/%Y"))

    if not duong_dan.exists():
        return tk

    with duong_dan.open(encoding="utf-8") as f:
        for dong in f:
            dong = dong.strip()
            if not dong:
                continue
            try:
                ban_ghi = json.loads(dong)
            except json.JSONDecodeError:
                continue

            ma = ban_ghi.get("ma_loi", "không rõ")
            dung = bool(ban_ghi.get("dung"))

            tk.tong_so += 1
            if dung:
                tk.so_dung += 1
            else:
                tk.so_bao_nham += 1

            muc = tk.theo_ma_loi.setdefault(ma, {"dung": 0, "bao_nham": 0})
            muc["dung" if dung else "bao_nham"] += 1

    tk.cac_quy_tac_hay_bao_nham = sorted(
        (
            {
                "ma_loi": ma,
                "bao_nham": so["bao_nham"],
                "dung": so["dung"],
                "ty_le_bao_nham": round(
                    so["bao_nham"] / max(1, so["bao_nham"] + so["dung"]), 2
                ),
            }
            for ma, so in tk.theo_ma_loi.items()
            if so["bao_nham"] > 0
        ),
        key=lambda m: (-m["ty_le_bao_nham"], -m["bao_nham"]),
    )[:15]

    return tk
