"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type {
  BaoCao,
  DoanHienThi,
  DongSoSanh,
  KetQuaSoSanh,
  Loi,
  MauVanBanTomTat,
  TomTatSua,
} from "./types";
import { lopMucDo, lopTrangThai } from "./types";

/**
 * Địa chỉ máy chủ kiểm tra.
 *
 * Mặc định KHÔNG ghi cứng "localhost" mà lấy đúng tên máy đang phục vụ trang
 * này rồi đổi sang cổng 8000.
 *
 * Vì sao quan trọng: khi đặt trên máy chủ của phường, người dùng mở trang từ
 * máy khác — ví dụ http://192.168.1.50:3000. Nếu ghi cứng localhost thì trình
 * duyệt sẽ gọi vào chính máy của người dùng chứ không phải máy chủ, và toàn bộ
 * hệ thống hỏng với thông báo "không kết nối được", trong khi máy chủ vẫn chạy
 * bình thường. Đây là lỗi rất khó đoán ra nếu chưa gặp bao giờ.
 *
 * Vẫn có thể ghi đè bằng biến môi trường NEXT_PUBLIC_API_URL khi cần đặt
 * backend ở máy khác với frontend.
 */
function diaChiMayChu(): string {
  const dat_san = process.env.NEXT_PUBLIC_API_URL;
  if (dat_san) return dat_san;
  if (typeof window === "undefined") return "http://localhost:8000";
  return `${window.location.protocol}//${window.location.hostname}:8000`;
}

const API = diaChiMayChu();

const DINH_DANG_NHAN = [".docx", ".doc"];

export default function Trang() {
  const [dangXuLy, setDangXuLy] = useState(false);
  const [dangKeo, setDangKeo] = useState(false);
  const [baoCao, setBaoCao] = useState<BaoCao | null>(null);
  const [fileGoc, setFileGoc] = useState<File | null>(null);
  const [loiHeThong, setLoiHeThong] = useState<string | null>(null);
  const oChonFile = useRef<HTMLInputElement>(null);

  const guiFile = useCallback(async (file: File) => {
    setLoiHeThong(null);
    setBaoCao(null);
    setFileGoc(null);

    const duoi = "." + (file.name.split(".").pop() ?? "").toLowerCase();
    if (!DINH_DANG_NHAN.includes(duoi)) {
      setLoiHeThong(
        `Chưa hỗ trợ định dạng ${duoi}. Hiện nhận file .docx và .doc.`
      );
      return;
    }

    setDangXuLy(true);
    try {
      const duLieu = new FormData();
      duLieu.append("file", file);

      const phanHoi = await fetch(`${API}/api/kiem-tra`, {
        method: "POST",
        body: duLieu,
      });

      if (!phanHoi.ok) {
        const chiTiet = await phanHoi.json().catch(() => null);
        setLoiHeThong(
          chiTiet?.detail ??
            `Máy chủ trả về lỗi ${phanHoi.status}. Vui lòng thử lại.`
        );
        return;
      }

      setBaoCao((await phanHoi.json()) as BaoCao);
      setFileGoc(file);
    } catch {
      setLoiHeThong(
        "Không kết nối được tới máy chủ kiểm tra. " +
          "Kiểm tra xem máy chủ đã bật chưa, hoặc báo cho quản trị viên."
      );
    } finally {
      setDangXuLy(false);
    }
  }, []);

  const khiTha = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDangKeo(false);
      const file = e.dataTransfer.files?.[0];
      if (file) void guiFile(file);
    },
    [guiFile]
  );

  return (
    <main className="khung">
      {/* Phần đầu mượn lối trình bày của văn bản hành chính: dòng phân cấp
          cơ quan chủ quản → cơ quan ban hành, rồi tên, rồi đường kẻ đôi. */}
      <header className="dau-trang">
        <div className="nhan-don-vi">
          <span>Ủy ban nhân dân tỉnh Quảng Ninh</span>
          <span className="ngan-cach" aria-hidden="true">
            —
          </span>
          <b>Ủy ban nhân dân phường Đông Triều</b>
        </div>
        <h1>Trợ lý kiểm tra văn bản hành chính</h1>
        <p className="phu">
          Kiểm tra thể thức theo Nghị định 30/2020/NĐ-CP, cấu trúc số và ký
          hiệu, trật tự căn cứ pháp lý, hiệu lực của văn bản được viện dẫn,
          chính tả và dữ liệu cá nhân — trước khi trình ký.
        </p>
      </header>

      <TieuDeMuc so="I" chu="Chọn văn bản cần kiểm tra" />

      <VungTaiFile
        dangKeo={dangKeo}
        dangXuLy={dangXuLy}
        oChonFile={oChonFile}
        onTha={khiTha}
        onKeoVao={(e) => {
          e.preventDefault();
          setDangKeo(true);
        }}
        onKeoRa={() => setDangKeo(false)}
        onChon={(e) => {
          const file = e.target.files?.[0];
          if (file) void guiFile(file);
        }}
      />

      {loiHeThong && (
        <div className="canh-bao-he-thong" role="alert">
          <b>Không kiểm tra được</b>
          <p>{loiHeThong}</p>
        </div>
      )}

      {baoCao && <KetQua baoCao={baoCao} fileGoc={fileGoc} />}

      <footer className="chan-trang">
        <p>
          Kết quả kiểm tra mang tính hỗ trợ. Người soạn thảo và người ký vẫn
          chịu trách nhiệm cuối cùng về nội dung và thể thức văn bản.
        </p>
        <p>
          Hệ thống chạy hoàn toàn trong mạng nội bộ của phường. Nội dung văn bản
          không được gửi ra bất kỳ dịch vụ bên ngoài nào, và file tải lên bị xóa
          ngay sau khi kiểm tra xong.
        </p>
      </footer>
    </main>
  );
}

/* ------------------------------------------------------------------ */

function VungTaiFile({
  dangKeo,
  dangXuLy,
  oChonFile,
  onTha,
  onKeoVao,
  onKeoRa,
  onChon,
}: {
  dangKeo: boolean;
  dangXuLy: boolean;
  oChonFile: React.RefObject<HTMLInputElement | null>;
  onTha: (e: React.DragEvent) => void;
  onKeoVao: (e: React.DragEvent) => void;
  onKeoRa: () => void;
  onChon: (e: React.ChangeEvent<HTMLInputElement>) => void;
}) {
  const lop = ["vung-tha", dangKeo ? "dang-keo" : "", dangXuLy ? "dang-xu-ly" : ""]
    .filter(Boolean)
    .join(" ");

  return (
    <div
      className={lop}
      onDrop={onTha}
      onDragOver={onKeoVao}
      onDragLeave={onKeoRa}
      onClick={() => !dangXuLy && oChonFile.current?.click()}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          if (!dangXuLy) oChonFile.current?.click();
        }
      }}
      role="button"
      tabIndex={0}
      aria-label="Chọn hoặc kéo thả file văn bản để kiểm tra"
    >
      {dangXuLy ? (
        <>
          <h2>
            <span className="dang-cho" aria-hidden="true" />
            Đang kiểm tra…
          </h2>
          <p>Đọc cấu trúc file và đối chiếu với bộ quy tắc thể thức.</p>
        </>
      ) : (
        <>
          <h2>Kéo file văn bản vào đây</h2>
          <p>hoặc bấm để chọn file từ máy</p>
          <div className="dinh-dang">.docx · .doc · tối đa 25 MB</div>
        </>
      )}

      <input
        ref={oChonFile}
        type="file"
        className="an"
        accept=".docx,.doc"
        onChange={onChon}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ */

function KetQua({
  baoCao,
  fileGoc,
}: {
  baoCao: BaoCao;
  fileGoc: File | null;
}) {
  const { van_ban: vb, thong_ke: tk, cac_loi } = baoCao;
  const [the, setThe] = useState<"loi" | "van-ban" | "doi-chieu">("loi");

  return (
    <section aria-label="Kết quả kiểm tra">
      <TieuDeMuc
        so="II"
        chu="Thông tin văn bản"
        ghiBen={`${vb.so_doan} đoạn · ${vb.so_tu} từ`}
      />

      <div className="the">
        <div className="the-dau">
          <h3>{vb.ten_file}</h3>
          <button
            className="nut nho"
            onClick={() => window.print()}
            title="In toàn bộ báo cáo để kẹp vào hồ sơ"
          >
            In báo cáo
          </button>
        </div>
        <div className="the-than">
          <div className="luoi-thong-tin">
            <OThongTin nhan="Loại văn bản" giaTri={vb.loai_van_ban} />
            <OThongTin nhan="Số, ký hiệu" giaTri={vb.so_ky_hieu} />
            <OThongTin nhan="Cơ quan ban hành" giaTri={vb.co_quan_ban_hanh} />
            <OThongTin nhan="Ngày ban hành" giaTri={vb.ngay_ban_hanh} />
            <OThongTin nhan="Khổ giấy" giaTri={vb.kho_giay} />
            <OThongTin nhan="Trích yếu" giaTri={vb.trich_yeu} />
          </div>

          {vb.da_qua_chuyen_doi && (
            <p className="ghi-chu-chuyen-doi">
              File .doc đời cũ đã được chuyển đổi trước khi đọc. Chuyển đổi có
              thể làm lệch nhẹ lề và giãn dòng — các cảnh báo về hai mục này
              được đánh dấu cần người xác nhận.
            </p>
          )}

          {/* Giải thích hiểu lầm hay gặp nhất: người dùng tải bản đã sửa về,
              mở bằng Word, thấy chữ cũ và chữ mới hiện cùng lúc, tưởng file
              hỏng hoặc bị lệch. Thật ra file đúng, chỉ là Word đang hiện dấu
              vết thay đổi. */}
          {vb.so_thay_doi_chua_chap_nhan > 0 && (
            <div className="ghi-chu-theo-doi">
              <b>
                File này đang có {vb.so_thay_doi_chua_chap_nhan} dấu vết thay
                đổi chưa được chấp nhận.
              </b>
              <p>
                Mở bằng Word sẽ thấy <b>cả chữ cũ lẫn chữ mới cùng lúc</b> —
                chữ cũ gạch ngang, chữ mới gạch chân, kèm ghi chú ở lề. Văn bản
                <b> không bị lỗi</b>; đó là cách Word hiển thị các chỗ đã sửa để
                anh/chị soát lại.
              </p>
              <p className="cach-lam">
                Soát xong, trong Word vào thẻ <b>Xem lại</b> (Review) →{" "}
                <b>Chấp nhận</b> (Accept) → <b>Chấp nhận tất cả thay đổi</b>.
                Chữ cũ sẽ biến mất và văn bản trở lại bình thường.{" "}
                <b>Phải làm bước này trước khi trình ký hoặc gửi đi.</b>
              </p>
            </div>
          )}
        </div>
      </div>

      <TieuDeMuc so="III" chu="Kết quả kiểm tra" />

      <nav className="thanh-the" role="tablist" aria-label="Cách xem kết quả">
        <button
          role="tab"
          aria-selected={the === "loi"}
          className={the === "loi" ? "the-chon dang-chon" : "the-chon"}
          onClick={() => setThe("loi")}
        >
          Lỗi phát hiện
          {cac_loi.length > 0 && <span className="dem">{cac_loi.length}</span>}
        </button>
        <button
          role="tab"
          aria-selected={the === "van-ban"}
          className={the === "van-ban" ? "the-chon dang-chon" : "the-chon"}
          onClick={() => setThe("van-ban")}
        >
          Xem văn bản
        </button>
        <button
          role="tab"
          aria-selected={the === "doi-chieu"}
          className={the === "doi-chieu" ? "the-chon dang-chon" : "the-chon"}
          onClick={() => setThe("doi-chieu")}
        >
          Đối chiếu với mẫu
          {baoCao.so_sanh_mau &&
            baoCao.so_sanh_mau.so_thanh_phan_thieu > 0 && (
              <span className="dem canh-bao">
                {baoCao.so_sanh_mau.so_thanh_phan_thieu}
              </span>
            )}
        </button>
      </nav>

      {the === "van-ban" && (
        <XemVanBan cacDoan={baoCao.noi_dung_van_ban} cacLoi={cac_loi} />
      )}

      {the === "doi-chieu" && (
        <DoiChieuMau banDau={baoCao.so_sanh_mau} fileGoc={fileGoc} />
      )}

      {the === "loi" && (cac_loi.length === 0 ? (
        <div className="khong-loi">
          <h3>Không phát hiện lỗi nào</h3>
          <p>
            Văn bản đạt yêu cầu ở tất cả các mục đã kiểm tra. Xem danh sách phạm
            vi kiểm tra bên dưới để biết mục nào chưa được soát.
          </p>
        </div>
      ) : (
        <>
          <div className="thanh-thong-ke">
            <ODem lop="tong" so={tk.tong_so_loi} nhan="Tổng số" />
            <ODem lop="nghiem-trong" so={tk.nghiem_trong} nhan="Nghiêm trọng" />
            <ODem lop="can-sua" so={tk.can_sua} nhan="Cần sửa" />
            <ODem lop="nhac-nho" so={tk.nhac_nho} nhan="Nhắc nhở" />
          </div>

          <KhoiTaiFileDaSua baoCao={baoCao} fileGoc={fileGoc} />

          <div className="danh-sach-loi">
            {cac_loi.map((loi, i) => (
              <TheLoi
                key={`${loi.ma}-${i}`}
                loi={loi}
                maPhien={baoCao.ma_phien}
              />
            ))}
          </div>
        </>
      ))}

      <TieuDeMuc so="IV" chu="Phạm vi đã kiểm tra" />

      <div className="the">
        <div className="the-dau">
          <h3>Những mục đã soát và chưa soát</h3>
        </div>
        <div className="the-than pham-vi">
          <div className="da-chay">
            <h4>Đã kiểm tra</h4>
            <ul>
              {baoCao.cac_kiem_tra_da_chay.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </div>
          <div>
            <h4>Chưa kiểm tra ở giai đoạn này</h4>
            <ul>
              {baoCao.cac_kiem_tra_chua_chay.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */

/**
 * Dựng lại văn bản trên màn hình, kèm nhãn thành phần thể thức ở lề trái.
 *
 * Cố ý dựng GẦN ĐÚNG chứ không y hệt Word: mục đích là để người dùng nhận ra
 * đoạn nào là đoạn nào và thấy lỗi nằm ở chỗ nào. Dựng y hệt sẽ khiến người ta
 * tưởng đây là trình soạn thảo và tin vào những thứ màn hình không bảo đảm.
 */
function XemVanBan({
  cacDoan,
  cacLoi,
}: {
  cacDoan: DoanHienThi[];
  cacLoi: Loi[];
}) {
  const [hienNhan, setHienNhan] = useState(true);

  if (cacDoan.length === 0) {
    return (
      <div className="the">
        <div className="the-than">
          <p className="phu">Không đọc được nội dung văn bản.</p>
        </div>
      </div>
    );
  }

  // Gom lỗi theo đoạn để hiện ngay dưới đoạn có lỗi
  const loiTheoDoan = new Map<number, Loi[]>();
  for (const loi of cacLoi) {
    const i = loi.vi_tri.chi_so_doan;
    if (i === null) continue;
    const ds = loiTheoDoan.get(i) ?? [];
    ds.push(loi);
    loiTheoDoan.set(i, ds);
  }

  return (
    <div className="the khoi-van-ban">
      <div className="the-dau">
        <h3>Nội dung văn bản</h3>
        <label className="o-chon nho">
          <input
            type="checkbox"
            checked={hienNhan}
            onChange={(e) => setHienNhan(e.target.checked)}
          />
          <span>Hiện nhãn thành phần thể thức</span>
        </label>
      </div>

      <div className={hienNhan ? "trang-giay co-nhan" : "trang-giay"}>
        {cacDoan.map((doan) => {
          const loiCuaDoan = loiTheoDoan.get(doan.chi_so) ?? [];

          if (doan.la_dong_trong) {
            return <div key={doan.chi_so} className="doan-trong" />;
          }

          const kieu: React.CSSProperties = {
            textAlign:
              doan.can_le === "center"
                ? "center"
                : doan.can_le === "right"
                  ? "right"
                  : doan.can_le === "both"
                    ? "justify"
                    : "left",
            fontWeight: doan.in_dam ? 700 : 400,
            fontStyle: doan.in_nghieng ? "italic" : "normal",
            // Cỡ chữ Word tính theo pt; trên màn hình quy về em cho co giãn
            // được theo cỡ chữ người dùng đặt trong trình duyệt.
            fontSize: doan.co_chu_pt ? `${doan.co_chu_pt / 14}em` : undefined,
          };

          return (
            <div
              key={doan.chi_so}
              className={
                loiCuaDoan.length > 0 ? "doan-vb co-loi" : "doan-vb"
              }
            >
              {hienNhan && (
                <span className="nhan-thanh-phan">
                  {doan.ten_thanh_phan ??
                    (doan.trong_bang ? "trong bảng" : "—")}
                </span>
              )}
              <p style={kieu}>{doan.van_ban}</p>

              {loiCuaDoan.length > 0 && (
                <ul className="loi-ben-le">
                  {loiCuaDoan.map((loi, i) => (
                    <li key={i} className={lopMucDo(loi.muc_do)}>
                      <b>{loi.tieu_de}</b>
                      {loi.gia_tri_yeu_cau && <> → {loi.gia_tri_yeu_cau}</>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>

      <p className="ghi-chu-hien-thi">
        Đây là bản dựng lại gần đúng để đối chiếu, không phải bản in. Lề giấy,
        ngắt trang và bảng biểu hiển thị không giống hệt Word.
      </p>
    </div>
  );
}

/* ------------------------------------------------------------------ */

/**
 * Bảng đối chiếu văn bản với mẫu bố cục.
 *
 * So theo THÀNH PHẦN THỂ THỨC chứ không so từng dòng chữ — nội dung văn bản
 * của phường vốn phải khác nội dung mẫu, so chữ thì dòng nào cũng khác và
 * người đọc không rút ra được gì.
 */
function DoiChieuMau({
  banDau,
  fileGoc,
}: {
  banDau: KetQuaSoSanh | null;
  fileGoc: File | null;
}) {
  const [ketQua, setKetQua] = useState<KetQuaSoSanh | null>(banDau);
  const [cacMau, setCacMau] = useState<MauVanBanTomTat[]>([]);
  const [dangDoi, setDangDoi] = useState(false);
  const [loi, setLoi] = useState<string | null>(null);

  useEffect(() => {
    setKetQua(banDau);
  }, [banDau]);

  useEffect(() => {
    fetch(`${API}/api/danh-sach-mau`)
      .then((r) => (r.ok ? r.json() : []))
      .then((ds: MauVanBanTomTat[]) => setCacMau(ds))
      .catch(() => setCacMau([]));
  }, []);

  const doiMau = async (maMau: string) => {
    if (!fileGoc) return;
    setLoi(null);
    setDangDoi(true);
    try {
      const duLieu = new FormData();
      duLieu.append("file", fileGoc);
      const phanHoi = await fetch(
        `${API}/api/so-sanh?ma_mau=${encodeURIComponent(maMau)}`,
        { method: "POST", body: duLieu }
      );
      if (!phanHoi.ok) {
        setLoi(`Máy chủ trả về lỗi ${phanHoi.status}.`);
        return;
      }
      setKetQua((await phanHoi.json()) as KetQuaSoSanh);
    } catch {
      setLoi("Không kết nối được tới máy chủ để đối chiếu lại.");
    } finally {
      setDangDoi(false);
    }
  };

  const oChonMau = (
    <label className="chon-mau">
      <span>Đối chiếu theo mẫu</span>
      <select
        value={ketQua?.ma_mau ?? ""}
        disabled={dangDoi || !fileGoc}
        onChange={(e) => void doiMau(e.target.value)}
      >
        {!ketQua && <option value="">— chọn loại văn bản —</option>}
        {cacMau.map((m) => (
          <option key={m.ma} value={m.ma}>
            {m.ten}
          </option>
        ))}
      </select>
      {dangDoi && <span className="dang-cho" aria-hidden="true" />}
    </label>
  );

  if (!ketQua) {
    return (
      <div className="the">
        <div className="the-dau">
          <h3>Đối chiếu với mẫu</h3>
        </div>
        <div className="the-than">
          <p>
            <b>Chưa xác định được loại văn bản.</b> Hệ thống đoán loại từ dòng
            tên loại in đậm căn giữa — văn bản này không có dòng đó, hoặc dòng
            đó ghi một loại chưa có trong danh mục mẫu.
          </p>
          <p className="phu">
            Máy cố ý không đoán bừa: chọn nhầm mẫu thì cả bảng đối chiếu sai
            theo, mà anh/chị không biết vì sao. Xin chọn loại văn bản bên dưới.
          </p>
          {oChonMau}
          {loi && (
            <div className="canh-bao-he-thong" role="alert">
              <p>{loi}</p>
            </div>
          )}
        </div>
      </div>
    );
  }

  const { so_thanh_phan_khop, so_thanh_phan_thieu, so_thanh_phan_sai_cho } =
    ketQua;

  return (
    <div className="the khoi-doi-chieu">
      <div className="the-dau">
        <h3>Đối chiếu với mẫu {ketQua.ten_mau}</h3>
        {ketQua.tu_dong_nhan_dien && (
          <span className="the-nhan vi-tri">máy tự nhận diện</span>
        )}
      </div>

      <div className="the-than">
        <div className="tom-tat-doi-chieu">
          <ODem lop="khop" so={so_thanh_phan_khop} nhan="Đủ, đúng chỗ" />
          <ODem lop="thieu" so={so_thanh_phan_thieu} nhan="Thiếu" />
          <ODem lop="sai-cho" so={so_thanh_phan_sai_cho} nhan="Sai chỗ" />
        </div>

        {oChonMau}
        {loi && (
          <div className="canh-bao-he-thong" role="alert">
            <p>{loi}</p>
          </div>
        )}

        {ketQua.mo_ta && <p className="mo-ta-mau">{ketQua.mo_ta}</p>}

        <div className="bang-doi-chieu">
          <div className="hang tieu-de">
            <div className="cot-nhan">Thành phần</div>
            <div className="cot-toi">Văn bản của anh/chị</div>
            <div className="cot-mau">Mẫu theo quy định</div>
          </div>

          {ketQua.cac_dong.map((dong) => (
            <HangDoiChieu key={dong.ma_thanh_phan} dong={dong} />
          ))}
        </div>

        <p className="ghi-chu-hien-thi">
          Đối chiếu theo thành phần thể thức, không so từng dòng chữ — nội dung
          văn bản của phường vốn phải khác nội dung mẫu. Căn cứ:{" "}
          {ketQua.can_cu_quy_dinh}
        </p>
      </div>
    </div>
  );
}

function HangDoiChieu({ dong }: { dong: DongSoSanh }) {
  const lop = lopTrangThai(dong.trang_thai);

  return (
    <div className={`hang ${lop}`}>
      <div className="cot-nhan">
        <span className="ten">{dong.ten_thanh_phan}</span>
        <span className={`the-nhan tt-${lop}`}>{dong.trang_thai}</span>
        {dong.bat_buoc && dong.trang_thai === "thiếu" && (
          <span className="the-nhan nghiem-trong">bắt buộc</span>
        )}
      </div>

      <div className="cot-toi">
        {dong.ben_toi.length > 0 ? (
          dong.ben_toi.map((t, i) => <p key={i}>{t}</p>)
        ) : (
          <p className="trong">
            {dong.trang_thai === "thiếu"
              ? "— văn bản chưa có thành phần này —"
              : "— không có, và mẫu không bắt buộc —"}
          </p>
        )}

        {dong.khac_biet.length > 0 && (
          <ul className="khac-biet">
            {dong.khac_biet.map((k) => (
              <li key={k}>{k}</li>
            ))}
          </ul>
        )}
      </div>

      <div className="cot-mau">
        {dong.ben_mau ? (
          dong.ben_mau.split("\n").map((d, i) => <p key={i}>{d}</p>)
        ) : (
          <p className="trong">— mẫu không có thành phần này —</p>
        )}
        {dong.ghi_chu && <p className="ghi-chu-mau">{dong.ghi_chu}</p>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */

function KhoiTaiFileDaSua({
  baoCao,
  fileGoc,
}: {
  baoCao: BaoCao;
  fileGoc: File | null;
}) {
  const [dangTai, setDangTai] = useState(false);
  const [tomTat, setTomTat] = useState<TomTatSua | null>(null);
  const [loi, setLoi] = useState<string | null>(null);
  const [theoDoi, setTheoDoi] = useState(true);

  if (!fileGoc || baoCao.so_loi_tu_sua_duoc === 0) {
    return (
      <div className="khoi-tai-ve khong-sua-duoc">
        <p>
          <b>Không có lỗi nào máy tự sửa được.</b> Toàn bộ {baoCao.cac_loi.length}{" "}
          lỗi ở trên đều cần người soạn thảo quyết định — số ký hiệu, thứ tự căn
          cứ, tên cơ quan là những thứ máy sửa hộ thì dễ làm hỏng văn bản.
        </p>
      </div>
    );
  }

  const tai = async () => {
    setLoi(null);
    setDangTai(true);
    try {
      const duLieu = new FormData();
      duLieu.append("file", fileGoc);

      const phanHoi = await fetch(
        `${API}/api/sua-va-tai-ve?theo_doi_thay_doi=${theoDoi}`,
        { method: "POST", body: duLieu }
      );

      if (!phanHoi.ok) {
        const chiTiet = await phanHoi.json().catch(() => null);
        setLoi(chiTiet?.detail ?? `Máy chủ trả về lỗi ${phanHoi.status}.`);
        return;
      }

      // Bản tóm tắt nằm ở tiêu đề, mã hóa base64 vì tiêu đề HTTP
      // chỉ nhận ký tự ASCII còn nội dung thì có dấu tiếng Việt
      const tieuDe = phanHoi.headers.get("X-Tom-Tat-Sua");
      if (tieuDe) {
        try {
          const bytes = Uint8Array.from(atob(tieuDe), (c) => c.charCodeAt(0));
          setTomTat(JSON.parse(new TextDecoder().decode(bytes)) as TomTatSua);
        } catch {
          /* không đọc được tóm tắt thì vẫn cho tải file */
        }
      }

      const blob = await phanHoi.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      // Tên file nói rõ đây là bản nào. Hai bản trông rất khác nhau khi mở
      // ra, để trùng tên là người dùng lẫn ngay.
      a.download =
        fileGoc.name.replace(/\.docx?$/i, "") +
        (theoDoi ? " - da-sua (co danh dau).docx" : " - da-sua.docx");
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch {
      setLoi("Không kết nối được tới máy chủ để tạo file đã sửa.");
    } finally {
      setDangTai(false);
    }
  };

  return (
    <div className="khoi-tai-ve">
      <div className="tai-ve-dau">
        <div>
          <h3>Tải file đã sửa</h3>
          <p>
            Máy sửa được <b>{baoCao.so_loi_tu_sua_duoc}</b> lỗi có đáp án duy
            nhất — phông chữ, cỡ chữ, lề, giãn dòng, cụm từ viết sai.{" "}
            <b>{baoCao.so_loi_phai_sua_tay}</b> lỗi còn lại cần anh/chị quyết
            định, máy cố ý không đụng vào.
          </p>
        </div>
        <button className="nut chinh" onClick={tai} disabled={dangTai}>
          {dangTai ? (
            <>
              <span className="dang-cho" aria-hidden="true" />
              Đang tạo file…
            </>
          ) : (
            "Tải file đã sửa"
          )}
        </button>
      </div>

      {/* Trước đây chỗ này là một ô đánh dấu ghi "bật chế độ theo dõi thay
          đổi" — mô tả cơ chế chứ không nói hậu quả. Người dùng bật lên, mở
          file ra thấy chữ cũ chữ mới lẫn lộn và tưởng file hỏng. Giờ nêu
          thẳng file tải về sẽ TRÔNG THẾ NÀO. */}
      <fieldset className="chon-kieu-file">
        <legend>File tải về sẽ ở dạng nào?</legend>

        <label className={theoDoi ? "mot-kieu dang-chon" : "mot-kieu"}>
          <input
            type="radio"
            name="kieu-file"
            checked={theoDoi}
            onChange={() => setTheoDoi(true)}
          />
          <span>
            <b>Có đánh dấu chỗ đã sửa</b>
            <em>
              Mở bằng Word sẽ thấy cả chữ cũ lẫn chữ mới, chữ cũ gạch ngang.
              Soát xong phải vào <b>Xem lại → Chấp nhận tất cả</b> thì mới sạch.
              Chọn cách này khi cần cho người khác duyệt lại từng chỗ sửa.
            </em>
          </span>
        </label>

        <label className={!theoDoi ? "mot-kieu dang-chon" : "mot-kieu"}>
          <input
            type="radio"
            name="kieu-file"
            checked={!theoDoi}
            onChange={() => setTheoDoi(false)}
          />
          <span>
            <b>Đã sửa sẵn, dùng được ngay</b>
            <em>
              Các chỗ sửa đã áp thẳng vào văn bản, mở ra là dùng được luôn,
              không phải thao tác gì thêm. Đổi lại, không xem lại được máy đã
              sửa những gì — bản tóm tắt bên dưới liệt kê đủ.
            </em>
          </span>
        </label>
      </fieldset>

      {loi && (
        <div className="canh-bao-he-thong" role="alert">
          <b>Không tạo được file</b>
          <p>{loi}</p>
        </div>
      )}

      {tomTat && (
        <div className="tom-tat-sua">
          <div>
            <h4>Đã sửa tự động ({tomTat.so_thay_doi} chỗ)</h4>
            <ul>
              {tomTat.da_sua.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </div>
          <div>
            <h4>Máy cố ý không tự sửa</h4>
            <ul>
              {tomTat.phai_sua_tay.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */

/**
 * Tiêu đề mục đánh số La Mã.
 *
 * Dùng lối đánh số của văn bản hành chính chứ không phải tiêu đề trơn: người
 * dùng quen cấu trúc này, và khi in ra kẹp hồ sơ thì bản in có mục lục rõ ràng.
 */
function TieuDeMuc({
  so,
  chu,
  ghiBen,
}: {
  so: string;
  chu: string;
  ghiBen?: string;
}) {
  return (
    <div className="tieu-de-muc">
      <span className="so-muc" aria-hidden="true">
        {so}.
      </span>
      <h2>{chu}</h2>
      {ghiBen && <span className="ghi-ben">{ghiBen}</span>}
    </div>
  );
}

function OThongTin({ nhan, giaTri }: { nhan: string; giaTri: string | null }) {
  return (
    <div className="o-thong-tin">
      <span className="nhan">{nhan}</span>
      <span className={giaTri ? "gia-tri" : "gia-tri trong"}>
        {giaTri ?? "không nhận diện được"}
      </span>
    </div>
  );
}

function ODem({ lop, so, nhan }: { lop: string; so: number; nhan: string }) {
  return (
    <div className={`o-dem ${lop}`}>
      <div className="so">{so}</div>
      <div className="nhan">{nhan}</div>
    </div>
  );
}

/* ------------------------------------------------------------------ */

function TheLoi({ loi, maPhien }: { loi: Loi; maPhien: string | null }) {
  const lop = lopMucDo(loi.muc_do);
  const [daPhanHoi, setDaPhanHoi] = useState<boolean | null>(null);
  const [dangGui, setDangGui] = useState(false);

  const guiPhanHoi = async (dung: boolean) => {
    if (!maPhien || dangGui) return;
    setDangGui(true);
    // Hiện kết quả ngay, không bắt người dùng chờ máy chủ trả lời
    setDaPhanHoi(dung);
    try {
      await fetch(`${API}/api/phan-hoi`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ma_phien: maPhien,
          ma_loi: loi.ma,
          dung,
          muc_do: loi.muc_do,
          tieu_de: loi.tieu_de,
          trich_doan: loi.vi_tri.trich_doan,
        }),
      });
    } catch {
      setDaPhanHoi(null); // gửi hỏng thì cho bấm lại
    } finally {
      setDangGui(false);
    }
  };

  return (
    <article className={`loi ${lop}`}>
      <div className="loi-dau">
        <h4>{loi.tieu_de}</h4>
        <span className={`the-nhan ${lop}`}>{loi.muc_do}</span>
        {loi.vi_tri.chi_so_doan !== null && (
          <span className="the-nhan vi-tri">
            đoạn {loi.vi_tri.chi_so_doan + 1}
          </span>
        )}
        {loi.tu_sua_duoc && (
          <span className="the-nhan tu-sua">máy sửa được</span>
        )}
        {loi.can_nguoi_xac_nhan && (
          <span className="the-nhan xac-nhan">cần người xác nhận</span>
        )}
      </div>

      <p>{loi.mo_ta}</p>

      {loi.gia_tri_hien_tai && loi.gia_tri_yeu_cau && (
        <div className="doi-gia-tri">
          <span className="sai">{loi.gia_tri_hien_tai}</span>
          <span className="mui-ten">→</span>
          <span className="dung">{loi.gia_tri_yeu_cau}</span>
        </div>
      )}

      {loi.vi_tri.trich_doan && (
        <div className="trich-doan">{loi.vi_tri.trich_doan}</div>
      )}

      {loi.goi_y && (
        <div className="goi-y">
          <b>Cách sửa: </b>
          {loi.goi_y}
        </div>
      )}

      <div className="loi-chan">
        <span>Căn cứ: {loi.can_cu_quy_dinh}</span>
        {maPhien && (
          <span className="phan-hoi">
            {daPhanHoi === null ? (
              <>
                <span className="nhan-phan-hoi">Cảnh báo này có đúng không?</span>
                <button
                  className="nut nho"
                  onClick={() => void guiPhanHoi(true)}
                  disabled={dangGui}
                >
                  Đúng
                </button>
                <button
                  className="nut nho"
                  onClick={() => void guiPhanHoi(false)}
                  disabled={dangGui}
                >
                  Báo nhầm
                </button>
              </>
            ) : (
              <span className="da-phan-hoi">
                {daPhanHoi
                  ? "Đã ghi nhận: cảnh báo đúng"
                  : "Đã ghi nhận: báo nhầm — cảm ơn anh/chị"}
              </span>
            )}
          </span>
        )}
      </div>
    </article>
  );
}
