"""
Nhóm F — đối chiếu văn bản với mẫu bố cục của loại văn bản đó.

VÌ SAO KHÔNG SO TỪNG DÒNG CHỮ
-----------------------------
Cách làm hiển nhiên là đem văn bản của người dùng so chữ với một văn bản mẫu
rồi tô đỏ chỗ khác nhau. Cách đó ở đây gần như vô dụng: nội dung một tờ trình
của phường VỐN PHẢI khác nội dung tờ trình mẫu. So chữ thì dòng nào cũng khác,
người đọc nhận về một màn hình đỏ rực không rút ra được gì.

Cái công chức thật sự cần biết là ba câu:
    - Văn bản của tôi THIẾU thành phần nào so với quy định?
    - Thành phần nào ĐẶT SAI CHỖ?
    - Thành phần nào TRÌNH BÀY khác quy định?

Nên ở đây so theo THÀNH PHẦN THỂ THỨC, không so theo dòng. Mỗi dòng trong bảng
đối chiếu là một thành phần: bên trái là đoạn tương ứng trong văn bản của người
dùng, bên phải là đoạn mẫu.

PHÂN CÔNG GIỮA CÁC FILE CẤU HÌNH
--------------------------------
    mau_van_ban.yaml — loại văn bản này gồm thành phần nào, thứ tự ra sao
    nd30.yaml        — mỗi thành phần trình bày thế nào (phông, cỡ, đậm, căn lề)

Không chép lẫn sang nhau. Đổi cỡ chữ quy định thì chỉ sửa một chỗ.

Nhóm F KHÔNG tự báo lỗi mới. Những khác biệt về trình bày đã do Nhóm A báo rồi;
ở đây chỉ nhắc lại cho gọn trong bảng đối chiếu để người đọc thấy liền mạch.
Báo hai lần cùng một lỗi ở hai chỗ là làm người dùng đếm nhầm số lỗi.
"""

from __future__ import annotations

from ..docs.components import KHONG_XAC_DINH, TEN_LOAI, ThanhPhanNhanDien
from ..docs.docx_reader import TaiLieu
from ..models import (
    DongSoSanh,
    KetQuaSoSanh,
    Loi,
    MauVanBanTomTat,
    TrangThaiSoSanh,
)
from ..rules.loader import BoQuyTac, nap_mau_van_ban

# Dưới ngưỡng này thì việc nhận diện thành phần không đủ chắc để kết luận
# "văn bản thiếu thành phần" — nói thiếu mà thực ra là máy không nhận ra thì
# tệ hơn im lặng.
NGUONG_TIN_CAY = 0.6


def danh_sach_mau() -> list[MauVanBanTomTat]:
    """Danh sách mẫu cho ô chọn ở giao diện."""
    cau_hinh = nap_mau_van_ban()
    return [
        MauVanBanTomTat(
            ma=m["ma"], ten=m["ten"], mo_ta=(m.get("mo_ta") or "").strip() or None
        )
        for m in cau_hinh.get("cac_mau", [])
    ]


def _lay_mau(ma: str) -> dict | None:
    for m in nap_mau_van_ban().get("cac_mau", []):
        if m["ma"] == ma:
            return m
    return None


def doan_ma_mau(
    tai_lieu: TaiLieu, thanh_phan: dict[int, ThanhPhanNhanDien]
) -> str | None:
    """
    Đoán loại văn bản từ dòng tên loại đọc được.

    Trả None khi không chắc — để giao diện hỏi người dùng chọn thay vì đoán bừa.
    Đoán sai loại thì cả bảng đối chiếu sai theo, mà người dùng không hiểu vì sao.
    """
    cau_hinh = nap_mau_van_ban()

    ten_loai_doc_duoc = None
    for chi_so, nd in thanh_phan.items():
        if nd.ma_thanh_phan == TEN_LOAI and nd.do_tin_cay >= NGUONG_TIN_CAY:
            ten_loai_doc_duoc = tai_lieu.cac_doan[chi_so].van_ban.strip().upper()
            break

    if ten_loai_doc_duoc:
        for m in cau_hinh.get("cac_mau", []):
            for dau_hieu in m.get("nhan_dien", []):
                if dau_hieu.upper() in ten_loai_doc_duoc:
                    return m["ma"]
        return None

    # Không có tên loại. Đó chính là dấu hiệu của công văn — nhưng chỉ kết luận
    # khi có trích yếu dạng "V/v", vì thiếu tên loại cũng có thể là do văn bản
    # soạn thiếu thật.
    from ..docs.components import TRICH_YEU_CONG_VAN

    co_vv = any(
        nd.ma_thanh_phan == TRICH_YEU_CONG_VAN for nd in thanh_phan.values()
    )
    return "cong_van" if co_vv else None


class SoSanhVoiMau:
    def __init__(
        self,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        quy_tac: BoQuyTac,
        cac_loi: list[Loi] | None = None,
    ):
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.qt = quy_tac
        self.cac_loi = cac_loi or []
        self.cau_hinh = nap_mau_van_ban()

    def chay(self, ma_mau: str, tu_dong: bool = True) -> KetQuaSoSanh | None:
        mau = _lay_mau(ma_mau)
        if mau is None:
            return None

        ten_hien_thi = self.cau_hinh.get("ten_thanh_phan", {})

        # Gom các đoạn của văn bản theo thành phần, giữ nguyên thứ tự xuất hiện
        doan_theo_ma: dict[str, list[int]] = {}
        thu_tu_xuat_hien: list[str] = []
        for chi_so in sorted(self.thanh_phan):
            nd = self.thanh_phan[chi_so]
            if nd.ma_thanh_phan == KHONG_XAC_DINH:
                continue
            if nd.do_tin_cay < NGUONG_TIN_CAY:
                continue
            doan_theo_ma.setdefault(nd.ma_thanh_phan, []).append(chi_so)
            if nd.ma_thanh_phan not in thu_tu_xuat_hien:
                thu_tu_xuat_hien.append(nd.ma_thanh_phan)

        cac_dong: list[DongSoSanh] = []
        thu_tu_mong_doi = [
            tp["ma"] for tp in mau["bo_cuc"] if not tp.get("khong_duoc_co")
        ]

        for tp in mau["bo_cuc"]:
            ma = tp["ma"]
            ten = ten_hien_thi.get(ma, ma)
            bat_buoc = bool(tp.get("bat_buoc", True))
            ghi_chu = (tp.get("ghi_chu") or "").strip() or None
            mau_chu = tp.get("mau")
            co_trong_van_ban = ma in doan_theo_ma

            # Thành phần mà mẫu cấm có — ví dụ tên loại trong công văn
            if tp.get("khong_duoc_co"):
                if co_trong_van_ban:
                    cac_dong.append(
                        DongSoSanh(
                            ma_thanh_phan=ma,
                            ten_thanh_phan=ten,
                            trang_thai=TrangThaiSoSanh.KHONG_DUOC_CO,
                            ben_toi=self._lay_van_ban(doan_theo_ma[ma]),
                            cac_chi_so_doan=doan_theo_ma[ma],
                            ben_mau=None,
                            bat_buoc=False,
                            ghi_chu=ghi_chu,
                        )
                    )
                continue

            if not co_trong_van_ban:
                cac_dong.append(
                    DongSoSanh(
                        ma_thanh_phan=ma,
                        ten_thanh_phan=ten,
                        trang_thai=(
                            TrangThaiSoSanh.THIEU
                            if bat_buoc
                            else TrangThaiSoSanh.TUY_CHON_VANG
                        ),
                        ben_toi=[],
                        ben_mau=mau_chu,
                        bat_buoc=bat_buoc,
                        ghi_chu=ghi_chu,
                    )
                )
                continue

            cac_chi_so = doan_theo_ma[ma]
            trang_thai = TrangThaiSoSanh.KHOP
            if self._sai_thu_tu(ma, thu_tu_xuat_hien, thu_tu_mong_doi):
                trang_thai = TrangThaiSoSanh.SAI_THU_TU

            cac_dong.append(
                DongSoSanh(
                    ma_thanh_phan=ma,
                    ten_thanh_phan=ten,
                    trang_thai=trang_thai,
                    ben_toi=self._lay_van_ban(cac_chi_so),
                    cac_chi_so_doan=cac_chi_so,
                    ben_mau=mau_chu,
                    bat_buoc=bat_buoc,
                    ghi_chu=ghi_chu,
                    khac_biet=self._khac_biet_trinh_bay(cac_chi_so),
                )
            )

        ket_qua = KetQuaSoSanh(
            ma_mau=mau["ma"],
            ten_mau=mau["ten"],
            mo_ta=(mau.get("mo_ta") or "").strip() or None,
            tu_dong_nhan_dien=tu_dong,
            can_cu_quy_dinh=self.cau_hinh.get("can_cu", ""),
            cac_dong=cac_dong,
        )
        ket_qua.so_thanh_phan_khop = sum(
            1 for d in cac_dong if d.trang_thai == TrangThaiSoSanh.KHOP
        )
        ket_qua.so_thanh_phan_thieu = sum(
            1 for d in cac_dong if d.trang_thai == TrangThaiSoSanh.THIEU
        )
        ket_qua.so_thanh_phan_sai_cho = sum(
            1
            for d in cac_dong
            if d.trang_thai
            in (TrangThaiSoSanh.SAI_THU_TU, TrangThaiSoSanh.KHONG_DUOC_CO)
        )
        return ket_qua

    # ------------------------------------------------------------------
    def _lay_van_ban(self, cac_chi_so: list[int], toi_da: int = 4) -> list[str]:
        """
        Lấy nội dung các đoạn. Cắt bớt khi thành phần quá dài.

        Phần nội dung của một báo cáo có thể dài hàng trăm đoạn — đổ hết vào
        bảng đối chiếu thì bảng không đọc được nữa. Người muốn đọc đầy đủ đã
        có thẻ "Xem văn bản".
        """
        doan = [
            " ".join(self.tai_lieu.cac_doan[i].van_ban.split())
            for i in cac_chi_so
            if not self.tai_lieu.cac_doan[i].la_dong_trong
        ]
        if len(doan) <= toi_da:
            return doan
        con_lai = len(doan) - toi_da
        return doan[:toi_da] + [f"… còn {con_lai} đoạn nữa"]

    def _sai_thu_tu(
        self, ma: str, thuc_te: list[str], mong_doi: list[str]
    ) -> bool:
        """
        Thành phần này có đứng sau thành phần lẽ ra phải đứng sau nó không.

        Chỉ xét các thành phần cùng có mặt ở cả hai danh sách, vì thành phần
        vắng mặt đã được báo riêng ở dòng "thiếu".
        """
        chung = [m for m in mong_doi if m in thuc_te]
        if ma not in chung:
            return False
        vi_tri_dung = chung.index(ma)
        vi_tri_that = [m for m in thuc_te if m in chung].index(ma)
        return vi_tri_dung != vi_tri_that

    def _khac_biet_trinh_bay(self, cac_chi_so: list[int]) -> list[str]:
        """
        Nhắc lại các lỗi Nhóm A rơi vào đúng những đoạn này.

        Cố ý chỉ NHẮC LẠI chứ không tự sinh lỗi mới — xem docstring đầu file.
        """
        tap_chi_so = set(cac_chi_so)
        thay = []
        for loi in self.cac_loi:
            if loi.nhom.value != "A":
                continue
            if loi.vi_tri.chi_so_doan in tap_chi_so:
                thay.append(loi.tieu_de)
        # Bỏ trùng, giữ nguyên thứ tự
        da_co: set[str] = set()
        ket_qua = []
        for t in thay:
            if t not in da_co:
                da_co.add(t)
                ket_qua.append(t)
        return ket_qua


def so_sanh_voi_mau(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    quy_tac: BoQuyTac,
    cac_loi: list[Loi] | None = None,
    ma_mau: str | None = None,
) -> KetQuaSoSanh | None:
    """Điểm vào của Nhóm F. `ma_mau` để trống thì tự đoán loại văn bản."""
    tu_dong = ma_mau is None
    if ma_mau is None:
        ma_mau = doan_ma_mau(tai_lieu, thanh_phan)
    if ma_mau is None:
        return None
    return SoSanhVoiMau(tai_lieu, thanh_phan, quy_tac, cac_loi).chay(
        ma_mau, tu_dong=tu_dong
    )
