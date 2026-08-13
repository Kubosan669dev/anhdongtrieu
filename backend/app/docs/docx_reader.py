"""
Đọc file .docx ở mức cấu trúc XML bên trong (OOXML).

Vì sao không dùng thẳng python-docx cho phần này: python-docx trả về giá trị
đã khai báo trực tiếp trên đoạn văn, và trả về None khi thuộc tính được kế thừa
từ kiểu dáng (style) hoặc từ mặc định của tài liệu. Với việc kiểm tra thể thức
thì cái ta cần là **định dạng có hiệu lực thực tế** khi in ra giấy, nên phải tự
đi ngược chuỗi kế thừa:

    run (w:rPr)  ->  kiểu dáng của đoạn (w:pStyle -> w:style, có thể lồng nhau
                     qua w:basedOn)  ->  mặc định tài liệu (w:docDefaults)

Đây là lý do mô-đun này đọc XML trực tiếp. Toàn bộ kết quả là số đo tất định,
không có suy đoán.

Đơn vị trong OOXML:
    - twip: 1/20 point, 1440 twip = 1 inch = 25,4 mm
    - cỡ chữ (w:sz): nửa point, nên 26 = 13pt
    - giãn dòng (w:line) khi lineRule="auto": 240 = dòng đơn, 360 = 1,5 dòng
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from .ooxml_utils import cac_run_trong_doan

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}

TWIP_MOT_INCH = 1440
MM_MOT_INCH = 25.4
CM_MOT_INCH = 2.54


def _q(ten: str) -> str:
    """Tạo tên thẻ đầy đủ kèm namespace, ví dụ w:sz -> {...}sz"""
    return f"{{{W}}}{ten}"


def twip_sang_mm(twip: float) -> float:
    return twip / TWIP_MOT_INCH * MM_MOT_INCH


def twip_sang_cm(twip: float) -> float:
    return twip / TWIP_MOT_INCH * CM_MOT_INCH


def twip_sang_pt(twip: float) -> float:
    return twip / 20.0


def _doc_cong_tac(phan_tu, ten_thuoc_tinh: str) -> bool | None:
    """
    Đọc thuộc tính kiểu bật/tắt (w:b, w:i, w:caps).

    Quy ước OOXML: thẻ có mặt mà không có w:val nghĩa là BẬT.
    w:val="0" hoặc "false" nghĩa là TẮT. Thẻ vắng mặt nghĩa là không khai báo,
    phải đi tìm ở cấp kế thừa cao hơn — nên trả về None chứ không phải False.
    """
    if phan_tu is None:
        return None
    the = phan_tu.find(_q(ten_thuoc_tinh))
    if the is None:
        return None
    val = the.get(_q("val"))
    if val is None:
        return True
    return val not in ("0", "false", "off")


@dataclass
class ThuocTinhChu:
    """Định dạng chữ có hiệu lực thực tế của một đoạn văn hoặc một run."""

    phong: str | None = None
    co_chu_pt: float | None = None
    in_dam: bool = False
    in_nghieng: bool = False
    in_hoa_bang_dinh_dang: bool = False  # w:caps — chữ thường nhưng hiển thị hoa
    mau: str | None = None

    # Ba cờ nội bộ để phân biệt "khai báo là tắt" với "không khai báo".
    # Cần thiết vì w:b val="0" (tắt đậm) khác hẳn với việc vắng thẻ w:b
    # (không khai báo, phải đi tìm ở cấp kế thừa cao hơn).
    _co_khai_bao_dam: bool = False
    _co_khai_bao_nghieng: bool = False
    _co_khai_bao_hoa: bool = False

    def gop_voi(self, cha: ThuocTinhChu) -> ThuocTinhChu:
        """
        Lấy giá trị của chính mình, thiếu thì lấy của cấp kế thừa.

        Ba cờ khai báo cũng phải được truyền tiếp, vì chuỗi kế thừa có nhiều
        tầng: run -> kiểu dáng -> kiểu dáng cha -> mặc định tài liệu. Nếu không
        truyền, một khai báo "tắt đậm" ở tầng giữa sẽ bị tầng sau ghi đè nhầm.
        """
        return ThuocTinhChu(
            phong=self.phong if self.phong is not None else cha.phong,
            co_chu_pt=self.co_chu_pt if self.co_chu_pt is not None else cha.co_chu_pt,
            in_dam=self.in_dam if self._co_khai_bao_dam else cha.in_dam,
            in_nghieng=(
                self.in_nghieng if self._co_khai_bao_nghieng else cha.in_nghieng
            ),
            in_hoa_bang_dinh_dang=(
                self.in_hoa_bang_dinh_dang
                if self._co_khai_bao_hoa
                else cha.in_hoa_bang_dinh_dang
            ),
            mau=self.mau if self.mau is not None else cha.mau,
            _co_khai_bao_dam=self._co_khai_bao_dam or cha._co_khai_bao_dam,
            _co_khai_bao_nghieng=(
                self._co_khai_bao_nghieng or cha._co_khai_bao_nghieng
            ),
            _co_khai_bao_hoa=self._co_khai_bao_hoa or cha._co_khai_bao_hoa,
        )


@dataclass
class Run:
    """Một đoạn chữ liền mạch có cùng định dạng bên trong một đoạn văn."""

    van_ban: str
    chu: ThuocTinhChu


@dataclass
class DoanVan:
    """Một đoạn văn với toàn bộ định dạng đã được giải kế thừa."""

    chi_so: int
    van_ban: str
    ma_kieu_dang: str | None = None

    can_le: str | None = None  # left | center | right | both
    gian_dong: float | None = None  # tính theo số dòng, 1.0 = dòng đơn
    gian_dong_kieu: str = "auto"  # auto | exact | atLeast
    cach_truoc_pt: float = 0.0
    cach_sau_pt: float = 0.0
    thut_dau_dong_cm: float | None = None
    thut_trai_cm: float | None = None

    chu: ThuocTinhChu = field(default_factory=ThuocTinhChu)
    cac_run: list[Run] = field(default_factory=list)

    trong_bang: bool = False
    la_dong_trong: bool = False

    @property
    def dinh_dang_khong_dong_nhat(self) -> bool:
        """Đoạn văn có nhiều kiểu định dạng chữ khác nhau bên trong."""
        cac_run_co_chu = [r for r in self.cac_run if r.van_ban.strip()]
        if len(cac_run_co_chu) < 2:
            return False
        dau = cac_run_co_chu[0].chu
        return any(
            r.chu.phong != dau.phong
            or r.chu.co_chu_pt != dau.co_chu_pt
            or r.chu.in_dam != dau.in_dam
            for r in cac_run_co_chu[1:]
        )


@dataclass
class TrangGiay:
    """Thông số khổ giấy và lề của một phần (section) trong tài liệu."""

    rong_mm: float | None = None
    cao_mm: float | None = None
    huong: str = "dọc"

    le_tren_mm: float | None = None
    le_duoi_mm: float | None = None
    le_trai_mm: float | None = None
    le_phai_mm: float | None = None

    an_so_trang_dau: bool = False  # w:titlePg


@dataclass
class TaiLieu:
    """Toàn bộ nội dung và định dạng đọc được từ một file .docx."""

    duong_dan: str
    cac_doan: list[DoanVan] = field(default_factory=list)
    trang: TrangGiay = field(default_factory=TrangGiay)

    co_danh_so_trang: bool = False
    so_trang_o_dau_trang: bool = False
    so_trang_can_giua: bool = False

    da_qua_chuyen_doi: bool = False  # true nếu nguồn là .doc đã convert

    # Số dấu vết theo dõi thay đổi CHƯA được chấp nhận còn nằm trong file.
    #
    # Cần biết con số này vì nó giải thích một hiểu lầm rất hay gặp: người dùng
    # tải bản đã sửa về, mở bằng Word, và thấy văn bản "bị lệch" — chữ cũ và
    # chữ mới hiện cùng lúc, chữ cũ gạch ngang. Thật ra file vẫn đúng, chỉ là
    # Word đang hiển thị ở chế độ xem dấu vết. Có con số này thì báo cáo nói
    # thẳng được điều đó thay vì để người dùng tự đoán.
    so_thay_doi_chua_chap_nhan: int = 0

    @property
    def toan_van(self) -> str:
        return "\n".join(d.van_ban for d in self.cac_doan)


class BoDocDocx:
    """Đọc một file .docx và trả về đối tượng TaiLieu."""

    def __init__(self, duong_dan: str | Path):
        self.duong_dan = Path(duong_dan)
        self._zip: zipfile.ZipFile | None = None
        self._styles_root = None
        self._mac_dinh_chu = ThuocTinhChu()
        self._mac_dinh_doan: dict = {}
        self._cache_kieu_dang: dict[str, ThuocTinhChu] = {}

    # ------------------------------------------------------------------
    # Điểm vào
    # ------------------------------------------------------------------
    def doc(self) -> TaiLieu:
        with zipfile.ZipFile(self.duong_dan) as z:
            self._zip = z
            self._nap_styles()

            xml_tai_lieu = z.read("word/document.xml")
            root = etree.fromstring(xml_tai_lieu)

            tai_lieu = TaiLieu(duong_dan=str(self.duong_dan))
            tai_lieu.cac_doan = self._doc_cac_doan(root)
            tai_lieu.trang = self._doc_trang_giay(root)
            self._doc_thong_tin_so_trang(z, tai_lieu)
            tai_lieu.so_thay_doi_chua_chap_nhan = self._dem_dau_vet_thay_doi(root)

            return tai_lieu

    @staticmethod
    def _dem_dau_vet_thay_doi(root) -> int:
        """
        Đếm dấu vết theo dõi thay đổi chưa được chấp nhận.

        Gồm cả bốn loại: chữ chèn thêm, chữ đã xóa, đổi định dạng chữ và đổi
        định dạng đoạn. Đếm đủ bốn mới phản ánh đúng cái người dùng nhìn thấy
        trên màn hình Word — chỉ đếm chữ thì bỏ sót các bóng chú thích định
        dạng ở lề, vốn chiếm phần lớn số dấu vết.
        """
        return sum(
            len(root.findall(f".//{{{W}}}{ten}"))
            for ten in ("ins", "del", "rPrChange", "pPrChange")
        )

    # ------------------------------------------------------------------
    # Kiểu dáng và giá trị mặc định của tài liệu
    # ------------------------------------------------------------------
    def _nap_styles(self) -> None:
        assert self._zip is not None
        try:
            xml = self._zip.read("word/styles.xml")
        except KeyError:
            return

        self._styles_root = etree.fromstring(xml)

        # docDefaults — tầng đáy của chuỗi kế thừa
        rpr_mac_dinh = self._styles_root.find(
            "w:docDefaults/w:rPrDefault/w:rPr", NS
        )
        if rpr_mac_dinh is not None:
            self._mac_dinh_chu = self._doc_rpr(rpr_mac_dinh)

        ppr_mac_dinh = self._styles_root.find(
            "w:docDefaults/w:pPrDefault/w:pPr", NS
        )
        if ppr_mac_dinh is not None:
            self._mac_dinh_doan = self._doc_ppr_tho(ppr_mac_dinh)

    def _tim_kieu_dang(self, ma: str):
        if self._styles_root is None:
            return None
        for kieu in self._styles_root.findall("w:style", NS):
            if kieu.get(_q("styleId")) == ma:
                return kieu
        return None

    def _chu_cua_kieu_dang(self, ma: str | None, da_duyet: set | None = None) -> ThuocTinhChu:
        """
        Lấy định dạng chữ của một kiểu dáng, đi ngược theo chuỗi w:basedOn.
        Có chống lặp vô hạn vì file hỏng đôi khi tạo vòng kế thừa.
        """
        if ma is None:
            return ThuocTinhChu()
        if ma in self._cache_kieu_dang:
            return self._cache_kieu_dang[ma]

        da_duyet = da_duyet or set()
        if ma in da_duyet:
            return ThuocTinhChu()
        da_duyet.add(ma)

        kieu = self._tim_kieu_dang(ma)
        if kieu is None:
            return ThuocTinhChu()

        rpr = kieu.find("w:rPr", NS)
        cua_minh = self._doc_rpr(rpr) if rpr is not None else ThuocTinhChu()

        based_on = kieu.find("w:basedOn", NS)
        if based_on is not None:
            ma_cha = based_on.get(_q("val"))
            cua_cha = self._chu_cua_kieu_dang(ma_cha, da_duyet)
            ket_qua = cua_minh.gop_voi(cua_cha)
        else:
            ket_qua = cua_minh

        self._cache_kieu_dang[ma] = ket_qua
        return ket_qua

    def _doan_cua_kieu_dang(self, ma: str | None, da_duyet: set | None = None) -> dict:
        """Tương tự nhưng cho thuộc tính đoạn văn (w:pPr)."""
        if ma is None:
            return {}
        da_duyet = da_duyet or set()
        if ma in da_duyet:
            return {}
        da_duyet.add(ma)

        kieu = self._tim_kieu_dang(ma)
        if kieu is None:
            return {}

        ppr = kieu.find("w:pPr", NS)
        cua_minh = self._doc_ppr_tho(ppr) if ppr is not None else {}

        based_on = kieu.find("w:basedOn", NS)
        if based_on is not None:
            cua_cha = self._doan_cua_kieu_dang(based_on.get(_q("val")), da_duyet)
            gop = dict(cua_cha)
            gop.update({k: v for k, v in cua_minh.items() if v is not None})
            return gop

        return cua_minh

    # ------------------------------------------------------------------
    # Đọc thuộc tính chữ (w:rPr)
    # ------------------------------------------------------------------
    def _doc_rpr(self, rpr) -> ThuocTinhChu:
        kq = ThuocTinhChu()
        if rpr is None:
            return kq

        fonts = rpr.find(_q("rFonts"))
        if fonts is not None:
            # Ưu tiên ascii vì tiếng Việt Unicode dùng nhánh này
            kq.phong = (
                fonts.get(_q("ascii"))
                or fonts.get(_q("hAnsi"))
                or fonts.get(_q("cs"))
            )

        sz = rpr.find(_q("sz"))
        if sz is not None and sz.get(_q("val")):
            try:
                kq.co_chu_pt = float(sz.get(_q("val"))) / 2.0
            except ValueError:
                pass

        dam = _doc_cong_tac(rpr, "b")
        if dam is not None:
            kq.in_dam = dam
            kq._co_khai_bao_dam = True

        nghieng = _doc_cong_tac(rpr, "i")
        if nghieng is not None:
            kq.in_nghieng = nghieng
            kq._co_khai_bao_nghieng = True

        hoa = _doc_cong_tac(rpr, "caps")
        if hoa is not None:
            kq.in_hoa_bang_dinh_dang = hoa
            kq._co_khai_bao_hoa = True

        color = rpr.find(_q("color"))
        if color is not None:
            kq.mau = color.get(_q("val"))

        return kq

    # ------------------------------------------------------------------
    # Đọc thuộc tính đoạn văn (w:pPr)
    # ------------------------------------------------------------------
    def _doc_ppr_tho(self, ppr) -> dict:
        kq: dict = {}
        if ppr is None:
            return kq

        jc = ppr.find(_q("jc"))
        if jc is not None:
            kq["can_le"] = jc.get(_q("val"))

        spacing = ppr.find(_q("spacing"))
        if spacing is not None:
            line = spacing.get(_q("line"))
            rule = spacing.get(_q("lineRule")) or "auto"
            if line:
                try:
                    gia_tri = float(line)
                    if rule == "auto":
                        # 240 twip = một dòng đơn
                        kq["gian_dong"] = gia_tri / 240.0
                    else:
                        # exact/atLeast: giá trị là twip tuyệt đối.
                        # Quy đổi tạm theo cỡ chữ 13pt (dòng đơn ~ 15,6pt)
                        kq["gian_dong"] = twip_sang_pt(gia_tri) / 15.6
                    kq["gian_dong_kieu"] = rule
                except ValueError:
                    pass

            truoc = spacing.get(_q("before"))
            if truoc:
                try:
                    kq["cach_truoc_pt"] = twip_sang_pt(float(truoc))
                except ValueError:
                    pass

            sau = spacing.get(_q("after"))
            if sau:
                try:
                    kq["cach_sau_pt"] = twip_sang_pt(float(sau))
                except ValueError:
                    pass

        ind = ppr.find(_q("ind"))
        if ind is not None:
            first = ind.get(_q("firstLine"))
            if first:
                try:
                    kq["thut_dau_dong_cm"] = twip_sang_cm(float(first))
                except ValueError:
                    pass
            trai = ind.get(_q("left")) or ind.get(_q("start"))
            if trai:
                try:
                    kq["thut_trai_cm"] = twip_sang_cm(float(trai))
                except ValueError:
                    pass

        return kq

    # ------------------------------------------------------------------
    # Đọc toàn bộ các đoạn văn
    # ------------------------------------------------------------------
    def _doc_cac_doan(self, root) -> list[DoanVan]:
        cac_doan: list[DoanVan] = []
        body = root.find("w:body", NS)
        if body is None:
            return cac_doan

        chi_so = 0
        # Duyệt theo thứ tự tài liệu, kể cả đoạn nằm trong bảng
        for p in body.iter(_q("p")):
            trong_bang = any(
                to.tag == _q("tc") for to in p.iterancestors()
            )
            doan = self._doc_mot_doan(p, chi_so, trong_bang)
            cac_doan.append(doan)
            chi_so += 1

        return cac_doan

    def _doc_mot_doan(self, p, chi_so: int, trong_bang: bool) -> DoanVan:
        ppr = p.find(_q("pPr"))

        ma_kieu = None
        if ppr is not None:
            pstyle = ppr.find(_q("pStyle"))
            if pstyle is not None:
                ma_kieu = pstyle.get(_q("val"))

        # Chuỗi kế thừa cho thuộc tính đoạn: mặc định -> kiểu dáng -> khai báo trực tiếp
        thuoc_tinh_doan = dict(self._mac_dinh_doan)
        thuoc_tinh_doan.update(self._doan_cua_kieu_dang(ma_kieu))
        thuoc_tinh_doan.update(
            {k: v for k, v in self._doc_ppr_tho(ppr).items() if v is not None}
        )

        # Chuỗi kế thừa cho chữ: mặc định tài liệu -> kiểu dáng của đoạn
        chu_nen = self._chu_cua_kieu_dang(ma_kieu).gop_voi(self._mac_dinh_chu)

        # rPr đặt trong pPr áp cho dấu kết đoạn, cũng là mức kế thừa cho các run
        rpr_trong_ppr = ppr.find(_q("rPr")) if ppr is not None else None
        if rpr_trong_ppr is not None:
            chu_nen = self._doc_rpr(rpr_trong_ppr).gop_voi(chu_nen)

        cac_run: list[Run] = []
        cac_manh_van_ban: list[str] = []

        # Dùng bộ duyệt riêng chứ không phải findall: findall chỉ lấy con
        # trực tiếp nên bỏ sót chữ nằm trong siêu liên kết và trong thẻ
        # theo dõi thay đổi. Xem giải thích ở ooxml_utils.
        for r in cac_run_trong_doan(p):
            van_ban_run = "".join(
                t.text or "" for t in r.findall(_q("t"))
            )
            # Thẻ ngắt dòng mềm và tab vẫn tính là khoảng trắng
            if r.find(_q("br")) is not None:
                van_ban_run += "\n"
            if r.find(_q("tab")) is not None:
                van_ban_run += "\t"

            if not van_ban_run:
                continue

            chu_run = self._doc_rpr(r.find(_q("rPr"))).gop_voi(chu_nen)
            cac_run.append(Run(van_ban=van_ban_run, chu=chu_run))
            cac_manh_van_ban.append(van_ban_run)

        van_ban = "".join(cac_manh_van_ban)

        # Định dạng đại diện của đoạn = định dạng của run chiếm nhiều chữ nhất.
        # Cách này chống được trường hợp một dấu cách lẻ mang định dạng lạ.
        cac_run_co_chu = [r for r in cac_run if r.van_ban.strip()]
        if cac_run_co_chu:
            chu_dai_dien = max(
                cac_run_co_chu, key=lambda r: len(r.van_ban.strip())
            ).chu
        else:
            chu_dai_dien = chu_nen

        return DoanVan(
            chi_so=chi_so,
            van_ban=van_ban,
            ma_kieu_dang=ma_kieu,
            can_le=thuoc_tinh_doan.get("can_le"),
            gian_dong=thuoc_tinh_doan.get("gian_dong"),
            gian_dong_kieu=thuoc_tinh_doan.get("gian_dong_kieu", "auto"),
            cach_truoc_pt=thuoc_tinh_doan.get("cach_truoc_pt", 0.0),
            cach_sau_pt=thuoc_tinh_doan.get("cach_sau_pt", 0.0),
            thut_dau_dong_cm=thuoc_tinh_doan.get("thut_dau_dong_cm"),
            thut_trai_cm=thuoc_tinh_doan.get("thut_trai_cm"),
            chu=chu_dai_dien,
            cac_run=cac_run,
            trong_bang=trong_bang,
            la_dong_trong=not van_ban.strip(),
        )

    # ------------------------------------------------------------------
    # Khổ giấy và lề
    # ------------------------------------------------------------------
    def _doc_trang_giay(self, root) -> TrangGiay:
        trang = TrangGiay()
        body = root.find("w:body", NS)
        if body is None:
            return trang

        # sectPr cuối body áp cho phần chính của tài liệu
        sect = body.find(_q("sectPr"))
        if sect is None:
            cac_sect = list(body.iter(_q("sectPr")))
            if not cac_sect:
                return trang
            sect = cac_sect[0]

        pg_sz = sect.find(_q("pgSz"))
        if pg_sz is not None:
            w = pg_sz.get(_q("w"))
            h = pg_sz.get(_q("h"))
            if w:
                trang.rong_mm = round(twip_sang_mm(float(w)), 1)
            if h:
                trang.cao_mm = round(twip_sang_mm(float(h)), 1)
            if pg_sz.get(_q("orient")) == "landscape":
                trang.huong = "ngang"

        pg_mar = sect.find(_q("pgMar"))
        if pg_mar is not None:
            def lay(ten: str) -> float | None:
                v = pg_mar.get(_q(ten))
                return round(twip_sang_mm(float(v)), 1) if v else None

            trang.le_tren_mm = lay("top")
            trang.le_duoi_mm = lay("bottom")
            trang.le_trai_mm = lay("left")
            trang.le_phai_mm = lay("right")

        trang.an_so_trang_dau = sect.find(_q("titlePg")) is not None

        return trang

    # ------------------------------------------------------------------
    # Đánh số trang — nằm trong header/footer chứ không nằm trong document.xml
    # ------------------------------------------------------------------
    def _doc_thong_tin_so_trang(self, z: zipfile.ZipFile, tai_lieu: TaiLieu) -> None:
        for ten_file in z.namelist():
            if not (
                ten_file.startswith("word/header")
                or ten_file.startswith("word/footer")
            ):
                continue

            try:
                root = etree.fromstring(z.read(ten_file))
            except etree.XMLSyntaxError:
                continue

            # Trường PAGE xuất hiện dưới hai dạng: w:fldSimple hoặc
            # chuỗi w:instrText nằm giữa cặp fldChar begin/end
            co_page = False
            for fld in root.iter(_q("fldSimple")):
                if "PAGE" in (fld.get(_q("instr")) or "").upper():
                    co_page = True
            for instr in root.iter(_q("instrText")):
                if instr.text and "PAGE" in instr.text.upper():
                    co_page = True

            if not co_page:
                continue

            tai_lieu.co_danh_so_trang = True
            if ten_file.startswith("word/header"):
                tai_lieu.so_trang_o_dau_trang = True

            # Kiểm tra căn giữa của đoạn chứa trường PAGE
            for p in root.iter(_q("p")):
                noi_dung_p = etree.tostring(p, encoding="unicode").upper()
                if "PAGE" not in noi_dung_p:
                    continue
                ppr = p.find(_q("pPr"))
                if ppr is not None:
                    jc = ppr.find(_q("jc"))
                    if jc is not None and jc.get(_q("val")) == "center":
                        tai_lieu.so_trang_can_giua = True


def doc_docx(duong_dan: str | Path) -> TaiLieu:
    """Hàm tiện dụng: đọc một file .docx và trả về đối tượng TaiLieu."""
    return BoDocDocx(duong_dan).doc()
