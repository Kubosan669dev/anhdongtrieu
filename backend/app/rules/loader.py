"""
Nạp bộ quy tắc thể thức từ file cấu hình.

Bộ quy tắc KHÔNG được viết cứng trong mã nguồn. Khi có nghị định mới thay thế
Nghị định 30/2020, cán bộ văn thư chỉ cần sửa file nd30.yaml là hệ thống áp
quy tắc mới, không phải đụng tới lập trình.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import yaml

THU_MUC_QUY_TAC = Path(__file__).parent


class BoQuyTac:
    """Bọc dữ liệu YAML lại để truy cập cho tiện và an toàn."""

    def __init__(self, du_lieu: dict[str, Any]):
        self._du_lieu = du_lieu

    @property
    def thong_tin(self) -> dict:
        return self._du_lieu.get("thong_tin", {})

    @property
    def ten_quy_dinh(self) -> str:
        return self.thong_tin.get("ten_van_ban", "Nghị định 30/2020/NĐ-CP")

    @property
    def trang_giay(self) -> dict:
        return self._du_lieu.get("trang_giay", {})

    @property
    def phong_chu(self) -> dict:
        return self._du_lieu.get("phong_chu", {})

    @property
    def doan_van_noi_dung(self) -> dict:
        return self._du_lieu.get("doan_van_noi_dung", {})

    @property
    def thanh_phan(self) -> dict:
        return self._du_lieu.get("thanh_phan", {})

    def quy_tac_thanh_phan(self, ma: str) -> dict | None:
        return self.thanh_phan.get(ma)

    @property
    def so_ky_hieu(self) -> dict:
        return self._du_lieu.get("so_ky_hieu", {})

    @property
    def ngay_thang(self) -> dict:
        return self._du_lieu.get("ngay_thang", {})

    @property
    def thang_bac_can_cu(self) -> list[dict]:
        return self._du_lieu.get("thang_bac_can_cu", [])

    @property
    def khong_phai_can_cu(self) -> list[dict]:
        return self._du_lieu.get("khong_phai_can_cu", [])

    @property
    def cum_tu_co_dinh(self) -> list[dict]:
        return self._du_lieu.get("cum_tu_co_dinh", [])


def _doc_yaml(ten_file: str) -> dict[str, Any]:
    duong_dan = THU_MUC_QUY_TAC / ten_file
    if not duong_dan.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file cấu hình: {duong_dan}. "
            "Kiểm tra lại thư mục backend/app/rules/"
        )
    with duong_dan.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@functools.lru_cache(maxsize=4)
def nap_bo_quy_tac(ten_file: str = "nd30.yaml") -> BoQuyTac:
    """Bộ quy tắc thể thức. Dùng chung cho mọi địa phương."""
    return BoQuyTac(_doc_yaml(ten_file))


@functools.lru_cache(maxsize=4)
def nap_cau_hinh_don_vi(ten_file: str = "don_vi.yaml") -> dict[str, Any]:
    """
    Cấu hình riêng của từng địa phương: tên đơn vị, danh mục cơ quan đã giải thể,
    từ điển riêng. Triển khai cho phường khác thì chỉ sửa file này.
    """
    return _doc_yaml(ten_file)


@functools.lru_cache(maxsize=4)
def nap_cau_hinh_nhay_cam(ten_file: str = "nhay_cam.yaml") -> dict[str, Any]:
    """Mẫu nhận diện dấu độ mật và dữ liệu cá nhân — Nhóm E."""
    return _doc_yaml(ten_file)


@functools.lru_cache(maxsize=4)
def nap_cau_hinh_chinh_ta(ten_file: str = "chinh_ta.yaml") -> dict[str, Any]:
    """Bảng âm đầu, bảng vần, quy tắc dấu câu — Nhóm B."""
    return _doc_yaml(ten_file)


@functools.lru_cache(maxsize=4)
def nap_mau_van_ban(ten_file: str = "mau_van_ban.yaml") -> dict[str, Any]:
    """Bố cục mẫu của từng loại văn bản hành chính — Nhóm F."""
    return _doc_yaml(ten_file)


@functools.lru_cache(maxsize=4)
def nap_danh_muc_hieu_luc(ten_file: str = "hieu_luc.yaml") -> dict[str, Any]:
    """Danh mục văn bản đã hết hiệu lực, do người tra và ghi — Nhóm C."""
    return _doc_yaml(ten_file)


@functools.lru_cache(maxsize=4)
def nap_bang_can_cu(ten_file: str = "can_cu_toi_thieu.yaml") -> dict[str, Any]:
    """
    Bảng căn cứ tối thiểu theo loại văn bản và theo lĩnh vực — Nhóm D.

    Phần `linh_vuc` là dữ liệu nghiệp vụ chưa kiểm chứng, không phải quy định.
    Đọc phần đầu file YAML trước khi sửa.
    """
    return _doc_yaml(ten_file)


def xoa_bo_nho_dem() -> None:
    """Gọi sau khi sửa file cấu hình để nạp lại mà không cần khởi động lại."""
    nap_bo_quy_tac.cache_clear()
    nap_cau_hinh_don_vi.cache_clear()
    nap_cau_hinh_nhay_cam.cache_clear()
    nap_cau_hinh_chinh_ta.cache_clear()
    nap_mau_van_ban.cache_clear()
    nap_danh_muc_hieu_luc.cache_clear()
    nap_bang_can_cu.cache_clear()
