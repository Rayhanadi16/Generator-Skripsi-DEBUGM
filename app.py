"""
Generator Laporan Tugas Akhir : tampilan aplikasi (Streamlit)
Jalankan:  streamlit run app.py
"""

import json
import re
from pathlib import Path
from datetime import date

import streamlit as st

from generator import (ATURAN_TAMBAHAN, FORMAT_DEB_SV_UGM, ROMAWI, MARGIN_MAX_CM, MARGIN_MIN_CM, SISI_MARGIN, STRUKTUR_BAB_BAWAAN, buat_dokumen,
                       format_dari, hitung_kata, jarak_footer_cm, judul_kapital, margin_bawaan, urutkan_kata_kunci)
from importer import daftar_tujuan, lacak_draft, susun_data, warna
from preview import halaman_html, kerangka
import autosave as asv
from autosave import _kosong as isian_kosong, sidik as sidik_isi
import pustaka as pst
import simpan_browser as sb
import pembaruan as pb
import sitasi
import impor_pustaka as ipt
import tabel_impor as tbi
import ekspor_pdf as epdf
import periksa_tulisan as ptl
import susun_isi as si
import tampilan as tp
from pengaturan import LINK_PANDUAN, MODE_WEB

if MODE_WEB:
    class _TanpaAutosave:
        """Versi web: tidak ada isian pengunjung yang ditulis ke disk server."""
        @staticmethod
        def info(): return None
        @staticmethod
        def cadangkan_sekarang(): return None
        @staticmethod
        def daftar_riwayat(): return []
    asv = _TanpaAutosave()

st.set_page_config(page_title="Generator Laporan TA", layout="wide")
ss = st.session_state
st.markdown(tp.css(ss.get("mode_gelap", False)), unsafe_allow_html=True)

FIELD_IDENTITAS = ["judul_id", "judul_en", "nama", "nim", "prodi", "tahun", "pembimbing",
                   "tahun_terdaftar", "fakultas", "tempat_ttd", "tanggal_ttd"]
FIELD_PENGESAHAN = ["tanggal_ujian", "ketua_nama", "ketua_nip", "pembimbing_nip", "anggota_nama",
                    "anggota_nip", "mengetahui_jabatan", "mengetahui_nama", "mengetahui_nip"]
FIELD_TEKS = ["kata_pengantar", "intisari", "kata_kunci", "abstract", "keywords", "istilah", "daftar_pustaka"]


# ---------------------------------------------------------------------------
# State: semua isian disimpan di session_state dengan kunci datar
# ---------------------------------------------------------------------------
def isi_default():
    if ss.get("_siap"):
        return
    for k in FIELD_IDENTITAS:
        ss[f"id_{k}"] = ""
    ss["id_tahun"] = str(date.today().year)
    ss["id_fakultas"] = "Sekolah Vokasi"
    ss["id_tempat_ttd"] = "Yogyakarta"
    for k in FIELD_PENGESAHAN:
        ss[f"pg_{k}"] = ""
    for k in FIELD_TEKS:
        ss[k] = ""
    ss["jml_bab"] = len(STRUKTUR_BAB_BAWAAN)
    for i, b in enumerate(STRUKTUR_BAB_BAWAAN):
        ss[f"bab{i}_judul"] = b["judul"]
        ss[f"bab{i}_n"] = len(b["subbab"])
        for j, s in enumerate(b["subbab"]):
            ss[f"bab{i}_s{j}_judul"] = s
            ss[f"bab{i}_s{j}_isi"] = ""
    ss["jml_lampiran"] = 0
    ss["abaikan_kata"] = []
    atur_margin(margin_bawaan())
    atur_tambahan(FORMAT_DEB_SV_UGM)
    isi_ref(pst.KOSONG)
    ss["rf_doi"] = ""
    ss["_siap"] = True


def atur_margin(nilai):
    for s in SISI_MARGIN:
        ss[f"mg_{s}"] = float(nilai[s])


def atur_tambahan(fmt):
    """Jarak antarparagraf dan ukuran huruf tabel (kunci mg_*, jadi ikut dijaga jaga_isian())."""
    for k in ATURAN_TAMBAHAN:
        ss[f"mg_{k}"] = float(fmt.get(k, FORMAT_DEB_SV_UGM[k]))


def tambahan_beda():
    return any(abs(float(ss.get(f"mg_{k}", FORMAT_DEB_SV_UGM[k])) - FORMAT_DEB_SV_UGM[k]) > 1e-9
               for k in ATURAN_TAMBAHAN)


def cb_tambahan_panduan():
    atur_tambahan(FORMAT_DEB_SV_UGM)
    ss["_pesan"] = ("success", "Jarak paragraf dan huruf tabel dikembalikan ke bawaan panduan.")


def margin_sekarang():
    bawaan = margin_bawaan()
    return {s: float(ss.get(f"mg_{s}", bawaan[s])) for s in SISI_MARGIN}


def cb_ganti_kata(kata, saran):
    n = ptl.ganti_semua(ss, kata, saran)
    ss["_pesan"] = ("success", f"“{kata}” diganti menjadi “{saran}” di {n} tempat.")


def cb_miringkan_kata(kata):
    n = ptl.jadikan_miring(ss, kata)
    ss["_pesan"] = ("success", f"“{kata}” dijadikan miring di {n} tempat.")


def cb_lebih_banyak_typo():
    ss["_typo_tampil"] = ss.get("_typo_tampil", TYPO_PER_HALAMAN) + TYPO_PER_HALAMAN


TYPO_PER_HALAMAN = 8   # saran ejaan lambat dihitung, jadi typo ditampilkan bertahap


def baris_lokasi(t):
    """Lokasi pertama sebagai keterangan, sisanya di dalam expander."""
    _, label, cuplikan = t["lokasi"][0]
    st.caption(f"{label}: {cuplikan_md(cuplikan)}")
    if len(t["lokasi"]) > 1:
        with st.expander(f"Lokasi lainnya ({len(t['lokasi']) - 1})"):
            for _, label, cuplikan in t["lokasi"][1:]:
                st.caption(f"{label}: {cuplikan_md(cuplikan)}")


def cb_abaikan_kata(kata):
    if kata not in ss["abaikan_kata"]:
        ss["abaikan_kata"] = ss["abaikan_kata"] + [kata]


def cb_kembalikan_kata(kata):
    ss["abaikan_kata"] = [k for k in ss["abaikan_kata"] if k != kata]


def cuplikan_md(cuplikan):
    """Cuplikan dari periksa_tulisan memakai ⟦ ⟧ sebagai penanda kata; di sini dijadikan teks tebal."""
    aman = re.sub(r"([\\`*_\[\]#|~$])", r"\\\1", cuplikan)
    return aman.replace("⟦", "**").replace("⟧", "**")


def cb_buka_yang_baru():
    ss["_yang_baru"] = "buka"


def cb_tutup_yang_baru():
    ss["_yang_baru"] = "tutup"


def _isi_yang_baru():
    terbaru, lama = pb.PEMBARUAN[0], pb.PEMBARUAN[1:3]
    st.caption(f"{pb.tanggal_teks(terbaru['tanggal'])} · {terbaru['judul']}")
    st.markdown("\n".join(f"- {p}" for p in terbaru["poin"]))
    if lama:
        with st.expander("Pembaruan sebelumnya"):
            for e in lama:
                st.markdown(f"**Versi {e['versi']}, {pb.tanggal_teks(e['tanggal'])}: {e['judul']}**\n"
                            + "\n".join(f"- {p}" for p in e["poin"]))
    if LINK_PANDUAN:
        st.markdown(f"Baca buku panduan: [Cara Pakai]({LINK_PANDUAN})")
    if st.button("Oke, mulai", type="primary", key="tutup_yang_baru"):
        ss["_yang_baru"] = "tutup"
        st.rerun()


try:   # on_dismiss: menutup lewat X, Esc, atau klik di luar juga dicatat, supaya jendela tidak muncul lagi
    jendela_yang_baru = st.dialog(f"Yang baru di versi {pb.VERSI}", on_dismiss=cb_tutup_yang_baru)(_isi_yang_baru)
except TypeError:   # Streamlit lama
    jendela_yang_baru = st.dialog(f"Yang baru di versi {pb.VERSI}")(_isi_yang_baru)


def cb_ganti_tema():
    ss["mode_gelap"] = not ss.get("mode_gelap", False)


def cb_margin_panduan():
    atur_margin(margin_bawaan())
    ss["_pesan"] = ("success", "Margin dikembalikan ke ukuran panduan.")


def kumpulkan_data():
    """Ubah isian form menjadi dict yang dibaca generator.py."""
    data = {
        "identitas": {k: ss.get(f"id_{k}", "") for k in FIELD_IDENTITAS},
        "pengesahan": {k: ss.get(f"pg_{k}", "") for k in FIELD_PENGESAHAN},
        "bab": [],
        "lampiran": [],
    }
    data["format"] = {f"margin_{s}_cm": v for s, v in margin_sekarang().items()}
    data["format"].update({k: float(ss.get(f"mg_{k}", FORMAT_DEB_SV_UGM[k])) for k in ATURAN_TAMBAHAN})
    data["abaikan_kata"] = list(ss.get("abaikan_kata", []))
    for k in FIELD_TEKS:
        data[k] = ss.get(k, "")
    for i in range(ss["jml_bab"]):
        bab = {"judul": ss.get(f"bab{i}_judul", ""), "subbab": []}
        for j in range(ss.get(f"bab{i}_n", 0)):
            bab["subbab"].append({"judul": ss.get(f"bab{i}_s{j}_judul", ""),
                                  "isi": ss.get(f"bab{i}_s{j}_isi", "")})
        data["bab"].append(bab)
    for k in range(ss["jml_lampiran"]):
        data["lampiran"].append({"judul": ss.get(f"lamp{k}_judul", ""),
                                 "isi": ss.get(f"lamp{k}_isi", ""),
                                 "gambar": ss.get(f"lamp{k}_gambar", "") or ""})
    return data


def muat_data(data):
    """Kebalikan kumpulkan_data(): isi form dari file progres (.json)."""
    for k in FIELD_IDENTITAS:
        ss[f"id_{k}"] = str(data.get("identitas", {}).get(k, "") or "")
    for k in FIELD_PENGESAHAN:
        ss[f"pg_{k}"] = str(data.get("pengesahan", {}).get(k, "") or "")
    for k in FIELD_TEKS:
        ss[k] = data.get(k, "") or ""
    fmt = format_dari(data)   # file progres lama tanpa "format" -> margin panduan
    atur_margin({s: fmt[f"margin_{s}_cm"] for s in SISI_MARGIN})
    atur_tambahan(fmt)
    babs = data.get("bab", [])
    ss["jml_bab"] = len(babs)
    for i, b in enumerate(babs):
        ss[f"bab{i}_judul"] = b.get("judul", "")
        subs = b.get("subbab", [])
        ss[f"bab{i}_n"] = len(subs)
        for j, s in enumerate(subs):
            ss[f"bab{i}_s{j}_judul"] = s.get("judul", "")
            ss[f"bab{i}_s{j}_isi"] = s.get("isi", "")
    ss["abaikan_kata"] = list(data.get("abaikan_kata") or [])   # file progres lama belum punya kunci ini
    ss["_panel"] = ss["_susun"] = ss["_yakin"] = None            # panel lama menunjuk subbab dari isian sebelumnya
    lamps = data.get("lampiran", [])
    ss["jml_lampiran"] = len(lamps)
    for k, l in enumerate(lamps):
        ss[f"lamp{k}_judul"] = l.get("judul", "")
        ss[f"lamp{k}_isi"] = l.get("isi", "")
        ss[f"lamp{k}_gambar"] = l.get("gambar", "")


# ----- bantuan daftar pustaka (isian sementara, tidak ikut file progres) -----
FIELD_REF = ["jenis", "penulis", "lembaga", "tahun", "judul", "wadah", "volume", "nomor", "halaman", "tautan"]


def isi_ref(isian):
    for k in FIELD_REF:
        ss[f"rf_{k}"] = isian.get(k, pst.KOSONG[k])


def ref_sekarang():
    return {k: ss.get(f"rf_{k}", pst.KOSONG[k]) for k in FIELD_REF}


def _ambil_ref(doi, judul_cadangan=""):
    try:
        isi_ref(pst.ambil_crossref(doi))
        ss["_pesan"] = ("success", "Rincian referensi terisi. Periksa dulu sebelum ditambahkan.")
    except pst.GagalAmbil as e:
        isi_ref({**pst.KOSONG, "judul": judul_cadangan, "tautan": f"https://doi.org/{doi}"})
        ss["_pesan"] = ("warning", str(e))


def cb_baca_pdf_ref():
    berkas = ss.get("upload_ref_pdf")
    if berkas is None:
        ss["_pesan"] = ("warning", "Pilih file PDF jurnalnya dulu.")
        return
    try:
        doi, judul = pst.cari_doi(berkas.getvalue())
    except pst.GagalAmbil as e:
        ss["_pesan"] = ("error", str(e))
        return
    if doi:
        _ambil_ref(doi, judul)
    else:
        isi_ref({**pst.KOSONG, "judul": judul})
        ss["_pesan"] = ("warning", "DOI tidak ditemukan di PDF ini. Tempel DOI-nya atau isi rinciannya sendiri.")


def cb_cari_doi_ref():
    doi = pst.rapikan_doi(ss.get("rf_doi", ""))
    if not doi:
        ss["_pesan"] = ("warning", "DOI tidak dikenali. Contoh: 10.1257/jel.52.1.5")
        return
    _ambil_ref(doi)


def cb_tambah_ref():
    baris = pst.format_apa(ref_sekarang())
    if not ss.get("rf_judul", "").strip():
        ss["_pesan"] = ("warning", "Isi judulnya dulu.")
        return
    lama = [b.strip() for b in ss.get("daftar_pustaka", "").splitlines() if b.strip()]
    if baris in lama:
        ss["_pesan"] = ("warning", "Referensi ini sudah ada di daftar pustaka.")
        return
    ss["daftar_pustaka"] = "\n".join(lama + [baris])
    isi_ref(pst.KOSONG)
    ss["rf_doi"] = ""
    ss["_pesan"] = ("success", "Referensi ditambahkan ke daftar pustaka.")


def cb_baca_impor_ref():
    berkas = ss.get("upload_impor_ref")
    if berkas is None:
        ss["_pesan"] = ("warning", "Pilih file .bib atau .ris dulu.")
        return
    try:
        daftar, peringatan = ipt.baca_berkas(berkas.name, berkas.getvalue())
    except ipt.GagalImpor as e:
        ss["_pesan"] = ("error", str(e))
        return
    ss["_impor_ref"], ss["_impor_peringatan"] = daftar, peringatan
    ss["_impor_nonce"] = ss.get("_impor_nonce", 0) + 1
    if not daftar:
        ss["_pesan"] = ("warning", "Tidak ada referensi yang bisa dibaca dari file ini.")


def cb_tambah_impor_ref():
    lama = [b.strip() for b in ss.get("daftar_pustaka", "").splitlines() if b.strip()]
    tambah, lewat = [], 0
    for i, isian in enumerate(ss.get("_impor_ref") or []):
        if not ss.get(f"impor{ss['_impor_nonce']}_{i}"):
            continue
        baris = pst.format_apa(isian)
        if baris in lama or baris in tambah:
            lewat += 1
        else:
            tambah.append(baris)
    if not tambah:
        ss["_pesan"] = ("warning", "Tidak ada referensi baru yang dicentang.")
        return
    ss["daftar_pustaka"] = "\n".join(lama + tambah)
    cb_batal_impor_ref()
    ss["_pesan"] = ("success", f"{len(tambah)} referensi ditambahkan ke daftar pustaka."
                    + (f" {lewat} dilewati karena sudah ada." if lewat else ""))


def cb_batal_impor_ref():
    ss["_impor_ref"], ss["_impor_peringatan"] = None, []


def cb_kosongkan_ref():
    isi_ref(pst.KOSONG)
    ss["rf_doi"] = ""


def cb_muat_progres():
    berkas = ss.get("upload_progres")
    if berkas is None:
        ss["_pesan"] = ("warning", "Pilih file progres (.json) dulu.")
        return
    try:
        data = json.loads(berkas.getvalue().decode("utf-8"))
        asv.cadangkan_sekarang()
        muat_data(data)
        ss["_pesan"] = ("success", "Progres berhasil dimuat.")
    except Exception as e:
        ss["_pesan"] = ("error", f"File tidak bisa dibaca: {e}")


def cb_muat_contoh():
    asv.cadangkan_sekarang()
    folder = Path(__file__).resolve().parent
    with open(folder / "contoh_data.json", encoding="utf-8") as fh:
        muat_data(json.load(fh))
    grafik = folder / "grafik_contoh.png"
    if grafik.exists():   # gambar contoh ikut dimuat supaya tidak perlu diupload sendiri
        ss["_gambar_simpan"] = {**ss.get("_gambar_simpan", {}), grafik.name: grafik.read_bytes()}
    ss["_pesan"] = ("success", "Data contoh dimuat. Lihat hasilnya di tahap 3, tab Preview.")


def cb_baca_tabel():
    berkas = ss.get("upload_tabel")
    if berkas is None:
        ss["_pesan"] = ("warning", "Pilih file .xlsx atau .csv dulu.")
        return
    try:
        if berkas.name.lower().endswith(".csv"):
            lembar = {"CSV": tbi.baca_csv(berkas.getvalue())}
        else:
            lembar = tbi.baca_xlsx(berkas.getvalue())
    except tbi.GagalTabel as e:
        ss["_pesan"] = ("error", str(e))
        return
    ss["_tabel_lembar"] = lembar
    ss["_tabel_nonce"] = ss.get("_tabel_nonce", 0) + 1


def daftar_subbab():
    return [(i, j) for i in range(ss["jml_bab"]) for j in range(ss[f"bab{i}_n"])]


def cb_sisipkan_tabel():
    penanda, tujuan = ss.get("_tabel_siap"), ss.get("tabel_tujuan")
    if not penanda or not tujuan:
        return
    nomor = tujuan.split(" ", 1)[0]   # "4.1 Deskripsi Data" -> bab 4, subbab 1
    i, j = (int(x) - 1 for x in nomor.split("."))
    kunci = f"bab{i}_s{j}_isi"
    lama = ss.get(kunci, "").rstrip()
    ss[kunci] = (lama + "\n" if lama else "") + penanda
    ss["tabel_judul"] = ss["tabel_sumber"] = ""
    ss["_pesan"] = ("success", f"Tabel disisipkan di akhir subbab {i + 1}.{j + 1}. Nomornya dihitung otomatis.")


# ----- panel kecil di bawah subbab (tambah gambar, atur susunan); hanya satu yang terbuka -----
def tutup_panel():
    ss["_panel"] = None
    ss["_yakin"] = None


def panel_terbuka(jenis, i, j, blok=None):
    return ss.get("_panel") == {"jenis": jenis, "i": i, "j": j, "blok": blok}


def cb_panel(jenis, i, j, blok=None):
    """Buka panel, atau tutup bila panel yang sama sedang terbuka. Nonce baru mengosongkan isian panelnya."""
    if panel_terbuka(jenis, i, j, blok):
        tutup_panel()
        return
    ss["_panel"] = {"jenis": jenis, "i": i, "j": j, "blok": blok}
    ss["_pn"] = ss.get("_pn", 0) + 1
    ss["_yakin"] = None


def simpan_gambar(berkas):
    """Simpan gambar yang diunggah dari panel subbab, dengan nama yang tidak menimpa gambar lain."""
    isi = berkas.getvalue()
    simpanan = dict(ss.get("_gambar_simpan", {}))
    nama = si.nama_bebas(berkas.name, isi, {**ss.get("_gambar_draft", {}), **simpanan})
    simpanan[nama] = isi
    ss["_gambar_simpan"] = simpanan
    return nama


def berkas_ditolak(berkas):
    batas = st.get_option("server.maxUploadSize")
    if berkas.size > batas * 1024 * 1024:
        ss["_pesan"] = ("error", f"Ukuran file melebihi batas {batas} MB. Perkecil dulu gambarnya.")
        return True
    return False


def cb_sisip_gambar(i, j):
    n = ss["_pn"]
    berkas, judul = ss.get(f"pn_file{n}"), (ss.get(f"pn_judul{n}") or "").strip()
    if berkas is None:
        ss["_pesan"] = ("warning", "Pilih file gambarnya dulu.")
        return
    if not judul:
        ss["_pesan"] = ("warning", "Isi judul gambar dulu. Nomornya dihitung otomatis.")
        return
    if berkas_ditolak(berkas):
        return
    kunci = f"bab{i}_s{j}_isi"
    pilihan = si.pilihan_letak(ss.get(kunci, ""))
    indeks, label = pilihan[min(ss.get(f"pn_letak{n}", len(pilihan) - 1), len(pilihan) - 1)]
    ss[kunci] = si.sisipkan_gambar(ss.get(kunci, ""), indeks, simpan_gambar(berkas), judul,
                                   ss.get(f"pn_sumber{n}", ""), ss.get(f"pn_lebar{n}", si.LEBAR_BAWAAN_CM))
    tutup_panel()
    letak = label.split(":")[0]
    ss["_pesan"] = ("success", f"Gambar ditambahkan {letak[0].lower() + letak[1:]}.")


def pilih_letak(i, j):
    pilihan = si.pilihan_letak(ss.get(f"bab{i}_s{j}_isi", ""))
    st.selectbox("Letak", range(len(pilihan)), index=len(pilihan) - 1, format_func=lambda x: pilihan[x][1],
                 key=f"pn_letak{ss['_pn']}")


def panel_tambah_gambar(i, j):
    n = ss["_pn"]
    with st.container(border=True):
        berkas = st.file_uploader("File gambar (png atau jpg)", type=["png", "jpg", "jpeg"], key=f"pn_file{n}")
        if berkas:
            st.image(berkas, width=200)
        c1, c2 = st.columns(2)
        c1.text_input("Judul gambar", key=f"pn_judul{n}", placeholder="mis. Grafik Penjualan 2021 sampai 2025")
        c2.text_input("Sumber (kosongkan bila olahan sendiri)", key=f"pn_sumber{n}")
        st.slider("Lebar (cm)", si.LEBAR_MIN_CM, si.LEBAR_MAX_CM, si.LEBAR_BAWAAN_CM, 0.5, key=f"pn_lebar{n}")
        pilih_letak(i, j)
        c1 = c2 = st.container(horizontal=True)
        c1.button("Sisipkan", type="primary", key=f"pn_sisip{n}", on_click=cb_sisip_gambar, args=(i, j))
        c2.button("Batal", key=f"pn_batal{n}", on_click=tutup_panel)


def cb_susun(i, j):
    ss["_susun"] = None if ss.get("_susun") == (i, j) else (i, j)
    tutup_panel()


def blok_subbab(i, j, k, jenis=None):
    """Blok ke-k di subbab itu, atau None bila teksnya sudah berubah sehingga blok itu bukan lagi yang dimaksud."""
    blok = si.pecah_blok(ss.get(f"bab{i}_s{j}_isi", ""))
    if k is None or k >= len(blok) or (jenis and blok[k]["jenis"] != jenis):
        return None
    return blok[k]


def cb_pindah_blok(i, j, k, arah):
    kunci = f"bab{i}_s{j}_isi"
    ss[kunci] = si.pindah_blok(ss.get(kunci, ""), k, arah)
    tutup_panel()


def cb_hapus_blok(i, j, k):
    tanda = f"blok_{i}_{j}_{k}"
    blok = blok_subbab(i, j, k)
    if blok is None:
        return
    if ss.get("_yakin") != tanda:   # klik pertama hanya meminta konfirmasi
        ss["_panel"] = None
        ss["_yakin"] = tanda
        return
    kunci = f"bab{i}_s{j}_isi"
    ss[kunci] = si.hapus_blok(ss[kunci], k)
    tutup_panel()
    if blok["jenis"] == "gambar":
        ss["_pesan"] = ("success", "Gambar dihapus dari subbab ini. Filenya masih ada di tab Gambar & logo.")
    else:
        ss["_pesan"] = ("success", "Judul sub-subbab dihapus. Paragraf di bawahnya tetap ada.")


def cb_ubah_gambar(i, j, k):
    n = ss["_pn"]
    if blok_subbab(i, j, k, "gambar") is None:
        tutup_panel()
        return
    judul, berkas = (ss.get(f"pn_judul{n}") or "").strip(), ss.get(f"pn_file{n}")
    if not judul:
        ss["_pesan"] = ("warning", "Judul gambar tidak boleh kosong.")
        return
    if berkas is not None and berkas_ditolak(berkas):
        return
    kunci = f"bab{i}_s{j}_isi"
    ss[kunci] = si.ubah_gambar(ss[kunci], k, judul, ss.get(f"pn_sumber{n}", ""), ss.get(f"pn_lebar{n}"),
                               simpan_gambar(berkas) if berkas is not None else None)
    tutup_panel()
    ss["_pesan"] = ("success", "Gambar diperbarui.")


def cb_unggah_hilang(i, j, k):
    """Unggah file untuk penanda gambar yang filenya belum ada; disimpan dengan nama yang tertulis di penanda."""
    blok, berkas = blok_subbab(i, j, k, "gambar"), ss.get(f"pn_file{ss['_pn']}")
    if blok is None or berkas is None:
        ss["_pesan"] = ("warning", "Pilih file gambarnya dulu.")
        return
    if berkas_ditolak(berkas):
        return
    ss["_gambar_simpan"] = {**ss.get("_gambar_simpan", {}), blok["data"]["file"]: berkas.getvalue()}
    tutup_panel()
    ss["_pesan"] = ("success", "File gambar tersimpan.")


def judul_sudah_ada(i, j, judul, kecuali=None):
    blok = si.pecah_blok(ss.get(f"bab{i}_s{j}_isi", ""))
    return any(b["jenis"] == "subjudul" and k != kecuali and b["data"]["judul"].lower() == judul.lower()
               for k, b in enumerate(blok))


def cb_sisip_subjudul(i, j):
    n = ss["_pn"]
    judul = si.bersihkan_subjudul(ss.get(f"pn_judul{n}"))
    if not judul:
        ss["_pesan"] = ("warning", "Isi judul sub-subbabnya dulu.")
        return
    kunci = f"bab{i}_s{j}_isi"
    kembar = judul_sudah_ada(i, j, judul)
    pilihan = si.pilihan_letak(ss.get(kunci, ""))
    indeks, _ = pilihan[min(ss.get(f"pn_letak{n}", len(pilihan) - 1), len(pilihan) - 1)]
    ss[kunci] = si.sisipkan_subjudul(ss.get(kunci, ""), indeks, judul)
    tutup_panel()
    ss["_pesan"] = (("warning", f"Sub-subbab ditambahkan, tetapi judul “{judul}” sudah ada di subbab ini.") if kembar
                    else ("success", "Sub-subbab ditambahkan. Nomornya dihitung otomatis."))


def cb_ubah_subjudul(i, j, k):
    judul = si.bersihkan_subjudul(ss.get(f"pn_judul{ss['_pn']}"))
    if blok_subbab(i, j, k, "subjudul") is None:
        tutup_panel()
        return
    if not judul:
        ss["_pesan"] = ("warning", "Judul sub-subbab tidak boleh kosong.")
        return
    kunci = f"bab{i}_s{j}_isi"
    ss[kunci] = si.ubah_subjudul(ss[kunci], k, judul)
    tutup_panel()
    ss["_pesan"] = ("success", "Judul sub-subbab diubah.")


def nomor_subjudul_baru(i, j, indeks_sisip):
    """Nomor yang akan didapat sub-subbab bila disisipkan di posisi itu, mis. '2.1.3'."""
    data = kumpulkan_data()
    if not data["bab"][i]["subbab"][j]["judul"].strip():
        return None
    sub = data["bab"][i]["subbab"][j]
    sub["isi"] = si.sisipkan_subjudul(sub["isi"], indeks_sisip, "x")
    blok = si.pecah_blok(sub["isi"])
    k = indeks_sisip if blok and indeks_sisip < len(blok) - 1 else len(blok) - 1
    return si.nomor_blok(data, i, j).get(k)


def panel_tambah_subjudul(i, j):
    n = ss["_pn"]
    with st.container(border=True):
        st.text_input("Judul sub-subbab", key=f"pn_judul{n}", placeholder="mis. Teori Perilaku Terencana")
        pilih_letak(i, j)
        pilihan = si.pilihan_letak(ss.get(f"bab{i}_s{j}_isi", ""))
        letak = min(ss.get(f"pn_letak{n}", len(pilihan) - 1), len(pilihan) - 1)
        nomor = nomor_subjudul_baru(i, j, pilihan[letak][0])
        st.caption(f"Akan menjadi {nomor}." if nomor else "Isi judul subbabnya dulu supaya sub-subbab ini bernomor.")
        c1 = c2 = st.container(horizontal=True)
        c1.button("Sisipkan", type="primary", key=f"pn_sisip{n}", on_click=cb_sisip_subjudul, args=(i, j))
        c2.button("Batal", key=f"pn_batal{n}", on_click=tutup_panel)


def panel_ubah_subjudul(i, j, k, judul, aksi=cb_ubah_subjudul):
    n = ss["_pn"]
    with st.container(border=True):
        st.text_input("Judul sub-subbab", value=judul, key=f"pn_judul{n}")
        c1 = c2 = st.container(horizontal=True)
        c1.button("Simpan", type="primary", key=f"pn_simpan{n}", on_click=aksi, args=(i, j, k))
        c2.button("Batal", key=f"pn_batal{n}", on_click=tutup_panel)


def md_aman(teks):
    for c in "\\*_`$[":
        teks = teks.replace(c, "\\" + c)
    return teks


def tombol_ikon(wadah, ikon, bantuan, kunci, aksi, args, **opsi):
    wadah.button("", icon=f":material/{ikon}:", help=bantuan, key=kunci, on_click=aksi, args=args, **opsi)


def panel_ubah_gambar(i, j, k, data):
    n = ss["_pn"]
    with st.container(border=True):
        c1, c2 = st.columns(2)
        c1.text_input("Judul gambar", value=data["judul"], key=f"pn_judul{n}")
        c2.text_input("Sumber (kosongkan bila olahan sendiri)", value=data["sumber"], key=f"pn_sumber{n}")
        st.slider("Lebar (cm)", si.LEBAR_MIN_CM, si.LEBAR_MAX_CM,
                  min(max(data["lebar"], si.LEBAR_MIN_CM), si.LEBAR_MAX_CM), 0.5, key=f"pn_lebar{n}")
        st.file_uploader("Ganti file gambar (opsional)", type=["png", "jpg", "jpeg"], key=f"pn_file{n}")
        c1 = c2 = st.container(horizontal=True)
        c1.button("Simpan", type="primary", key=f"pn_simpan{n}", on_click=cb_ubah_gambar, args=(i, j, k))
        c2.button("Batal", key=f"pn_batal{n}", on_click=tutup_panel)


def panel_unggah_hilang(i, j, k, nama):
    n = ss["_pn"]
    with st.container(border=True):
        st.file_uploader(f"File untuk {nama}", type=["png", "jpg", "jpeg"], key=f"pn_file{n}")
        c1 = c2 = st.container(horizontal=True)
        c1.button("Simpan", type="primary", key=f"pn_simpan{n}", on_click=cb_unggah_hilang, args=(i, j, k))
        c2.button("Batal", key=f"pn_batal{n}", on_click=tutup_panel)


def susunan_subbab(i, j):
    """Daftar blok satu subbab dengan tombol pindah, ubah, dan hapus."""
    teks = ss.get(f"bab{i}_s{j}_isi", "")
    blok = si.pecah_blok(teks)
    if not blok:
        st.caption("Subbab ini masih kosong.")
        return
    nomor = si.nomor_blok(kumpulkan_data(), i, j)
    gambar = kumpulkan_gambar()
    with st.container(border=True, key=f"susun_{i}_{j}"):
        st.caption("Naik atau Turun memindahkan gambar, tabel, rumus, atau judul sub-subbab melewati satu blok. "
                   "Paragraf diedit di kotak teks di atas.")
        for k, b in enumerate(blok):
            jenis, data, ident = b["jenis"], b["data"], (i, j, k)
            baris = st.container(horizontal=True, vertical_alignment="center", key=f"blok_{i}_{j}_{k}")
            ada_file = jenis != "gambar" or data["file"] in gambar
            if jenis == "gambar":
                if ada_file:
                    baris.image(gambar[data["file"]], width=120)
                else:
                    baris.markdown('<div class="gbr-hilang">File gambar belum diupload</div>',
                                   unsafe_allow_html=True, width=120)
                baris.markdown(f"**{nomor.get(k, 'Gambar')}.** {md_aman(data['judul']) or '(tanpa judul)'}  \n"
                               f":small[lebar {data['lebar']:g} cm, file {md_aman(data['file'])}]", width="stretch")
            elif jenis == "tabel":
                baris.markdown(f":material/table: **{nomor.get(k, 'Tabel')}.** "
                               f"{md_aman(data['judul']) or '(tanpa judul)'}", width="stretch")
            elif jenis == "rumus":
                baris.markdown(f"**{nomor.get(k, 'Rumus')}** `{data['rumus']}`", width="stretch")
            elif jenis == "subjudul":
                baris.markdown(f"**{nomor.get(k, '')} {md_aman(data['judul'])}**", width="stretch")
            else:
                baris.markdown(f":small[{md_aman(si.cuplikan(b['teks'], 90))}]", width="stretch")
            if jenis != "paragraf" and jenis != "daftar":
                tombol_ikon(baris, "arrow_upward", "Naik", f"naik_{i}_{j}_{k}", cb_pindah_blok, (*ident, -1),
                            disabled=k == 0)
                tombol_ikon(baris, "arrow_downward", "Turun", f"turun_{i}_{j}_{k}", cb_pindah_blok, (*ident, 1),
                            disabled=k == len(blok) - 1)
            if jenis in ("gambar", "subjudul"):
                if jenis == "subjudul":
                    tombol_ikon(baris, "edit", "Ubah nama", f"ubah_{i}_{j}_{k}", cb_panel, ("ubah_subjudul", *ident))
                elif ada_file:
                    tombol_ikon(baris, "edit", "Ubah judul, sumber, lebar, atau file", f"ubah_{i}_{j}_{k}",
                                cb_panel, ("ubah_gambar", *ident))
                else:
                    tombol_ikon(baris, "upload", "Upload file gambarnya", f"unggah_{i}_{j}_{k}",
                                cb_panel, ("unggah", *ident))
                yakin = ss.get("_yakin") == f"blok_{i}_{j}_{k}"
                tombol_ikon(baris, "delete", "Klik sekali lagi untuk menghapus" if yakin else "Hapus dari subbab ini",
                            f"hapus_{i}_{j}_{k}", cb_hapus_blok, ident, type="primary" if yakin else "secondary")
                if yakin:
                    st.caption("Klik tombol hapus sekali lagi. " + (
                        "Gambar dihapus dari subbab ini, filenya tetap tersimpan." if jenis == "gambar"
                        else "Hanya judul sub-subbabnya yang dihapus, paragraf di bawahnya tetap ada."))
            if panel_terbuka("ubah_gambar", *ident):
                panel_ubah_gambar(*ident, data)
            elif panel_terbuka("unggah", *ident):
                panel_unggah_hilang(*ident, data["file"])
            elif panel_terbuka("ubah_subjudul", *ident):
                panel_ubah_subjudul(*ident, data["judul"])


def alat_subbab(i, j):
    """Tombol dan panel di bawah kotak isi satu subbab."""
    baris = st.container(horizontal=True)
    baris.button("Tambah gambar", key=f"tg_{i}_{j}", on_click=cb_panel, args=("gambar", i, j))
    baris.button("Tambah sub-subbab", key=f"ts_{i}_{j}", on_click=cb_panel, args=("subjudul", i, j))
    dibuka = ss.get("_susun") == (i, j)
    baris.button("Tutup susunan" if dibuka else "Atur susunan", key=f"as_{i}_{j}", on_click=cb_susun, args=(i, j))
    if panel_terbuka("gambar", i, j):
        panel_tambah_gambar(i, j)
    elif panel_terbuka("subjudul", i, j):
        panel_tambah_subjudul(i, j)
    if dibuka:
        susunan_subbab(i, j)


# ----- panel Kerangka laporan: nama dan urutan bab, subbab, dan sub-subbab -----
def tukar_subbab(i, j, k):
    return si.tukar_subbab(ss, i, j, k)


def sisip_subbab(i, j):
    return si.sisip_subbab(ss, i, j)


def hapus_subbab(i, j):
    return si.hapus_subbab(ss, i, j)


def tutup_semua_panel():
    """Indeks subbab berubah, jadi panel dan Atur susunan yang terbuka tidak lagi menunjuk subbab yang benar."""
    tutup_panel()
    ss["_susun"] = None


def cb_tambah_sub(i):
    sisip_subbab(i, ss[f"bab{i}_n"])
    tutup_semua_panel()


def cb_kr_pindah_sub(i, j, arah):
    if tukar_subbab(i, j, j + arah):
        tutup_semua_panel()


def cb_kr_sisip_sub(i, j):
    baru = sisip_subbab(i, j + 1)
    tutup_semua_panel()
    cb_panel("kr_sub", i, baru)      # langsung minta judulnya


def cb_kr_hapus_sub(i, j):
    tanda = f"sub_{i}_{j}"
    if ss.get("_yakin") != tanda:
        ss["_panel"] = None
        ss["_yakin"] = tanda
        return
    judul = ss.get(f"bab{i}_s{j}_judul", "").strip()
    hapus_subbab(i, j)
    tutup_semua_panel()
    ss["_pesan"] = ("success", f"Subbab “{judul}” dihapus." if judul else "Subbab dihapus.")


def cb_kr_simpan_judul(jenis, i, j=None, k=None):
    judul = " ".join((ss.get(f"pn_judul{ss['_pn']}") or "").split())
    if not judul:
        ss["_pesan"] = ("warning", "Judul tidak boleh kosong.")
        return
    if jenis == "kr_bab":
        ss[f"bab{i}_judul"] = judul
    elif jenis == "kr_sub":
        ss[f"bab{i}_s{j}_judul"] = judul
    else:
        judul = si.bersihkan_subjudul(judul)
        kunci = f"bab{i}_s{j}_isi"
        if jenis == "kr_subjudul_baru":
            kembar = judul_sudah_ada(i, j, judul)
            ss[kunci] = si.sisipkan_subjudul(ss.get(kunci, ""), len(si.pecah_blok(ss.get(kunci, ""))), judul)
            if kembar:
                tutup_panel()
                ss["_pesan"] = ("warning", f"Sub-subbab ditambahkan, tetapi judul “{judul}” sudah ada di subbab ini.")
                return
        elif blok_subbab(i, j, k, "subjudul") is not None:
            ss[kunci] = si.ubah_subjudul(ss[kunci], k, judul)
    tutup_panel()
    ss["_pesan"] = ("success", "Kerangka diperbarui. Daftar isi mengikuti.")


def cb_kr_pindah_bagian(i, j, k, arah):
    kunci = f"bab{i}_s{j}_isi"
    ss[kunci] = si.pindah_bagian(ss.get(kunci, ""), k, arah)
    tutup_panel()


def panel_judul(label, nilai, jenis, i, j=None, k=None):
    n = ss["_pn"]
    with st.container(border=True):
        st.text_input(label, value=nilai, key=f"pn_judul{n}")
        baris = st.container(horizontal=True)
        baris.button("Simpan", type="primary", key=f"pn_simpan{n}", on_click=cb_kr_simpan_judul, args=(jenis, i, j, k))
        baris.button("Batal", key=f"pn_batal{n}", on_click=tutup_panel)


def baris_terkunci(teks):
    st.markdown(f":material/lock: {teks} :small[· mengikuti panduan]")


def kerangka_laporan():
    """Susunan laporan seperti daftar isi, dengan aksi ubah nama, pindah, tambah, dan hapus."""
    st.caption("Daftar isi di file Word dibentuk dari judul-judul ini, jadi yang diubah di sini adalah judul aslinya. "
               "Judul ditampilkan seperti yang akan tercetak.")
    baris_terkunci("Halaman awal: Halaman Judul, Pengesahan, Pernyataan, Kata Pengantar, Daftar Isi, "
                   "Daftar Tabel dan Gambar, Intisari, Abstract")
    for i in range(ss["jml_bab"]):
        romawi = ROMAWI[i + 1] if i + 1 < len(ROMAWI) else str(i + 1)
        judul_bab = ss.get(f"bab{i}_judul", "")
        baris = st.container(horizontal=True, vertical_alignment="center", key=f"kr_bab_{i}")
        baris.markdown(f"**BAB {romawi} {md_aman(judul_bab.upper()) or '(belum berjudul)'}**", width="stretch")
        tombol_ikon(baris, "edit", "Ubah nama bab", f"kr_ubah_bab_{i}", cb_panel, ("kr_bab", i, None))
        if panel_terbuka("kr_bab", i, None):
            panel_judul("Judul bab", judul_bab, "kr_bab", i)
        n_sub, no_sub = ss[f"bab{i}_n"], 0
        for j in range(n_sub):
            judul = ss.get(f"bab{i}_s{j}_judul", "").strip()
            no_sub += bool(judul)
            isi = ss.get(f"bab{i}_s{j}_isi", "")
            baris = st.container(horizontal=True, vertical_alignment="center", key=f"kr_sub_{i}_{j}")
            baris.markdown(f"{i + 1}.{no_sub} {md_aman(judul_kapital(judul))}" if judul
                           else ":small[(subbab belum berjudul, tidak ikut dicetak)]", width="stretch")
            tombol_ikon(baris, "edit", "Ubah nama subbab", f"kr_ubah_{i}_{j}", cb_panel, ("kr_sub", i, j))
            tombol_ikon(baris, "arrow_upward", "Naik, beserta isinya", f"kr_naik_{i}_{j}", cb_kr_pindah_sub,
                        (i, j, -1), disabled=j == 0)
            tombol_ikon(baris, "arrow_downward", "Turun, beserta isinya", f"kr_turun_{i}_{j}", cb_kr_pindah_sub,
                        (i, j, 1), disabled=j == n_sub - 1)
            tombol_ikon(baris, "add", "Tambah subbab di bawah ini", f"kr_tambah_{i}_{j}", cb_kr_sisip_sub, (i, j))
            tombol_ikon(baris, "subdirectory_arrow_right", "Tambah sub-subbab di subbab ini", f"kr_baruss_{i}_{j}",
                        cb_panel, ("kr_subjudul_baru", i, j))
            yakin = ss.get("_yakin") == f"sub_{i}_{j}"
            tombol_ikon(baris, "delete", "Klik sekali lagi untuk menghapus" if yakin else "Hapus subbab",
                        f"kr_hapus_{i}_{j}", cb_kr_hapus_sub, (i, j), type="primary" if yakin else "secondary")
            if yakin:
                r = si.ringkasan_isi(isi)
                ikut = [f"{r[x]} {x}" for x in ("paragraf", "gambar", "tabel") if r[x]]
                st.warning("Klik tombol hapus sekali lagi untuk menghapus subbab ini"
                           + (f" beserta isinya: {', '.join(ikut)}." if ikut else ". Isinya masih kosong."))
            if panel_terbuka("kr_sub", i, j):
                panel_judul("Judul subbab", judul, "kr_sub", i, j)
            elif panel_terbuka("kr_subjudul_baru", i, j):
                panel_judul("Judul sub-subbab baru (ditaruh di akhir subbab ini)", "", "kr_subjudul_baru", i, j)
            no_ss = 0
            for k, b in enumerate(si.pecah_blok(isi)):
                if b["jenis"] != "subjudul":
                    continue
                no_ss += 1
                baris = st.container(horizontal=True, vertical_alignment="center", key=f"kr_ss_{i}_{j}_{k}")
                nomor = f"{i + 1}.{no_sub}.{no_ss} " if judul else ""
                baris.markdown(nomor + md_aman(judul_kapital(b["data"]["judul"])), width="stretch")
                tombol_ikon(baris, "edit", "Ubah nama sub-subbab", f"kr_ssubah_{i}_{j}_{k}", cb_panel,
                            ("kr_subjudul", i, j, k))
                tombol_ikon(baris, "arrow_upward", "Naik, beserta paragraf di bawahnya", f"kr_ssnaik_{i}_{j}_{k}",
                            cb_kr_pindah_bagian, (i, j, k, -1), disabled=not si.bisa_pindah_bagian(isi, k, -1))
                tombol_ikon(baris, "arrow_downward", "Turun, beserta paragraf di bawahnya", f"kr_ssturun_{i}_{j}_{k}",
                            cb_kr_pindah_bagian, (i, j, k, 1), disabled=not si.bisa_pindah_bagian(isi, k, 1))
                yakin = ss.get("_yakin") == f"blok_{i}_{j}_{k}"
                tombol_ikon(baris, "delete", "Klik sekali lagi untuk menghapus" if yakin else "Hapus sub-subbab",
                            f"kr_sshapus_{i}_{j}_{k}", cb_hapus_blok, (i, j, k),
                            type="primary" if yakin else "secondary")
                if yakin:
                    st.caption("Klik tombol hapus sekali lagi. Hanya judulnya yang dihapus, paragraf di bawahnya "
                               "tetap ada.")
                if panel_terbuka("kr_subjudul", i, j, k):
                    panel_judul("Judul sub-subbab", b["data"]["judul"], "kr_subjudul", i, j, k)
    baris_terkunci("Daftar Pustaka dan Lampiran")


def cb_tambah_bab():
    i = ss["jml_bab"]
    ss[f"bab{i}_judul"] = ""
    ss[f"bab{i}_n"] = 1
    ss[f"bab{i}_s0_judul"] = ""
    ss[f"bab{i}_s0_isi"] = ""
    ss["jml_bab"] = i + 1


def cb_hapus_bab():
    if ss["jml_bab"] > 1:
        ss["jml_bab"] -= 1


def cb_tambah_lampiran():
    k = ss["jml_lampiran"]
    ss[f"lamp{k}_judul"] = ""
    ss[f"lamp{k}_isi"] = ""
    ss[f"lamp{k}_gambar"] = ""
    ss["jml_lampiran"] = k + 1


def cb_hapus_lampiran():
    if ss["jml_lampiran"] > 0:
        ss["jml_lampiran"] -= 1


def cb_lacak_draft():
    berkas = ss.get("upload_draft")
    if berkas is None:
        ss["_pesan"] = ("warning", "Pilih file draft (.docx) dulu.")
        return
    try:
        ss["_draft"] = lacak_draft(berkas.getvalue())
    except Exception as e:
        ss["_pesan"] = ("error", f"Draft tidak bisa dibaca: {e}. Pastikan formatnya .docx.")
        return
    ss["_koreksi"] = {}
    ss["_draft_nonce"] = ss.get("_draft_nonce", 0) + 1


def cb_simpan_koreksi(id_blok, key):
    ss["_koreksi"][id_blok] = ss[key]


def cb_terapkan_draft():
    hasil = ss.get("_draft")
    if not hasil:
        return
    data, gambar = susun_data(hasil, ss.get("_koreksi", {}))
    sekarang = kumpulkan_data()
    data["identitas"] = sekarang["identitas"]
    data["pengesahan"] = sekarang["pengesahan"]
    data["format"] = sekarang["format"]      # margin yang sudah diatur tidak ikut tertimpa
    data["abaikan_kata"] = sekarang["abaikan_kata"]
    data["istilah"] = sekarang.get("istilah", "")
    for k in ("kata_pengantar", "intisari", "kata_kunci", "abstract", "keywords", "daftar_pustaka"):
        if not data.get(k):          # jangan hapus isian lama bila draft tidak memuatnya
            data[k] = sekarang.get(k, "")
    asv.cadangkan_sekarang()
    muat_data(data)
    ss["_gambar_draft"] = gambar
    ss["_pesan"] = ("success", "Isi draft sudah dimasukkan ke form. Cek tab Bab, lalu buat file Word.")


def cb_lanjutkan_autosave():
    if MODE_WEB:   # isinya ada di browser; diminta di akhir putaran ini dan diterapkan di putaran berikutnya
        ss["_sb_minta"] = ss.get("_sb_minta", 0) + 1
        ss["_autosave_status"] = "memuat"
        return
    try:
        data, gambar, logo = asv.muat()
        muat_data(data)
        ss["_gambar_simpan"] = gambar
        ss["_logo_simpan"] = logo
        ss["_pesan"] = ("success", "Pekerjaan terakhir berhasil dipulihkan.")
    except Exception as e:
        ss["_pesan"] = ("error", f"Autosave tidak bisa dibaca: {e}")
    ss["_autosave_status"] = "aktif"


def cb_mulai_baru():
    ss["_autosave_status"] = "aktif"
    if MODE_WEB:
        ss["_pesan"] = ("success", "Mulai dari awal. Simpanan lama di perangkat ini diganti begitu kamu mulai mengisi.")
        return
    asv.cadangkan_sekarang()   # pekerjaan lama tetap aman di Riwayat versi
    ss["_pesan"] = ("success", "Mulai dari awal. Pekerjaan sebelumnya tetap tersimpan di Riwayat versi.")


def cb_hapus_simpanan():
    ss["_sb_hapus"] = ss.get("_sb_hapus", 0) + 1
    ss["autosave_on"] = False
    ss["_autosave_sidik"] = None
    ss["_pesan"] = ("success", "Simpanan di perangkat ini dihapus dan simpan otomatis dimatikan.")


def terapkan_simpanan(muatan):
    """Isi form dari simpanan browser. Dipanggil sebelum widget dibuat, karena kunci widget tidak boleh diubah sesudahnya."""
    if muatan.get("galat") or not muatan.get("isian"):
        ss["_pesan"] = ("error", "Simpanan di perangkat ini tidak bisa dibaca.")
        return
    muat_data(muatan["isian"])
    ss["_gambar_simpan"] = {nama: sb.dari_b64(isi) for nama, isi in (muatan.get("gambar") or {}).items()}
    ss["_logo_simpan"] = sb.dari_b64(muatan.get("logo"))
    ss["_pesan"] = ("success", "Pekerjaan terakhir berhasil dipulihkan.")


def cb_pulihkan_riwayat():
    pilihan = ss.get("pilih_riwayat")
    if not pilihan:
        return
    try:
        data = asv.muat_riwayat(pilihan)
        asv.cadangkan_sekarang()
        muat_data(data)
        ss["_gambar_simpan"] = asv.muat_gambar()
        ss["_pesan"] = ("success", "Versi lama berhasil dipulihkan. Versi sebelum dipulihkan juga disimpan di riwayat.")
    except Exception as e:
        ss["_pesan"] = ("error", f"Versi ini tidak bisa dibaca: {e}")


def kumpulkan_gambar():
    gambar = dict(ss.get("_gambar_simpan", {}))
    gambar.update(ss.get("_gambar_draft", {}))
    gambar.update({g.name: g.getvalue() for g in (ss.get("upload_gambar") or [])})
    return gambar


def ambil_logo():
    if ss.get("upload_logo"):
        return ss["upload_logo"].getvalue()
    return ss.get("_logo_simpan")


def jaga_isian():
    """Pertahankan isian milik tahap yang sedang tidak dibuka.

    Streamlit menghapus nilai widget yang tidak dirender dalam satu putaran. Sejak navigasi dibagi empat tahap,
    hanya widget tahap aktif yang dirender, jadi tanpa ini isian Identitas hilang begitu pengguna pindah ke
    tahap Buat file. Menyalin kunci ke dirinya sendiri, sebelum widget apa pun dibuat, menjadikannya nilai biasa
    di session_state yang tidak ikut dibersihkan.
    """
    awalan = ("id_", "pg_", "bab", "lamp", "mg_", "rf_")
    lain = set(FIELD_TEKS) | {"mode_preview", "zoom_preview", "tabel_judul", "tabel_sumber", "tabel_koma"}
    for k in list(ss.keys()):
        if isinstance(k, str) and (k.startswith(awalan) or k in lain):
            ss[k] = ss[k]


def jaga_unggahan():
    """Salin gambar dan logo yang diunggah ke session_state biasa.

    Nilai file_uploader tidak bisa dijaga dengan cara jaga_isian(), jadi isinya disalin selagi uploadernya masih
    ada. Tanpa ini gambar hilang begitu pengguna meninggalkan tahap Bahan pendukung.
    """
    if ss.get("upload_gambar"):
        ss["_gambar_simpan"] = {**ss.get("_gambar_simpan", {}), **{g.name: g.getvalue() for g in ss["upload_gambar"]}}
    if ss.get("upload_logo"):
        ss["_logo_simpan"] = ss["upload_logo"].getvalue()


isi_default()
jaga_isian()
jaga_unggahan()

SIMPAN_BROWSER = MODE_WEB and sb.TERSEDIA

if ss.get("_sb_terima"):
    terapkan_simpanan(ss.pop("_sb_terima"))
    ss["_autosave_status"] = "aktif"

if "_autosave_status" not in ss:
    if SIMPAN_BROWSER:   # "cek": menunggu browser melapor ada simpanan atau tidak; selama itu jangan menyimpan
        ss["_autosave_status"] = "cek"
        ss["_autosave_info"] = None
    else:
        info_as = asv.info()
        ss["_autosave_status"] = "tanya" if (info_as and not info_as["kosong"]) else "aktif"
        ss["_autosave_info"] = info_as

MARGIN_PANDUAN = margin_bawaan()
margin = margin_sekarang()
margin_beda = any(abs(margin[s] - MARGIN_PANDUAN[s]) > 1e-9 for s in SISI_MARGIN)

# ---------------------------------------------------------------------------
# Sisi kiri: simpan / muat progres
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Progres")
    st.caption("Simpan isianmu sebagai file .json supaya bisa dilanjutkan lain waktu atau di komputer lain.")
    st.download_button("Simpan progres (.json)",
                       data=json.dumps(kumpulkan_data(), ensure_ascii=False, indent=2),
                       file_name="progres_ta.json", mime="application/json", width="stretch")
    st.file_uploader("Muat progres", type=["json"], key="upload_progres")
    st.button("Muat file progres", on_click=cb_muat_progres, width="stretch")
    if MODE_WEB:
        st.divider()
        if SIMPAN_BROWSER:
            st.subheader("Simpan otomatis")
            st.toggle("Simpan di perangkat ini", value=True, key="autosave_on")
            slot_status_simpan = st.container()
            st.markdown('<div class="catatan-sisi">Isian, gambar, dan logo disimpan di browser ini, <b>bukan di '
                        'server</b>, dan hanya terbaca di browser dan perangkat yang sama. Untuk pindah perangkat '
                        'atau berjaga-jaga, tetap pakai <b>Simpan progres (.json)</b>.</div>', unsafe_allow_html=True)
            st.button("Hapus simpanan di perangkat ini", on_click=cb_hapus_simpanan, width="stretch")
            st.caption("Hapus bila kamu memakai komputer bersama. Teks di kotak isian baru tercatat setelah kamu "
                       "klik di luar kotak atau menekan Ctrl/Cmd + Enter.")
        else:
            st.subheader("Isianmu tidak disimpan di server")
            st.markdown('<div class="catatan-sisi">Semua isian hanya ada di tab browser ini dan hilang kalau tab '
                        'ditutup atau lama tidak dipakai. <b>Klik Simpan progres (.json) secara berkala</b>, lalu '
                        'muat lagi file itu saat mau melanjutkan.</div>', unsafe_allow_html=True)
            st.caption("Teks di kotak isian baru tercatat setelah kamu klik di luar kotak atau menekan Ctrl/Cmd + Enter.")
    else:
        st.divider()
        st.subheader("Simpan otomatis")
        st.toggle("Aktif", value=True, key="autosave_on")
        if ss["_autosave_status"] == "tanya":
            st.caption("Menunggu pilihanmu: lanjutkan pekerjaan terakhir atau mulai dari awal.")
        elif not ss.get("autosave_on", True):
            st.caption("Simpan otomatis mati. Simpan progres secara manual sebelum menutup aplikasi.")
        elif ss.get("_autosave_waktu"):
            st.caption(f"Tersimpan pukul {ss['_autosave_waktu']:%H:%M:%S}")
        else:
            st.caption("Isian tersimpan setiap ada perubahan.")
        st.caption("Teks di kotak isian baru tersimpan setelah kamu klik di luar kotak atau menekan Cmd + Enter.")
        riwayat = asv.daftar_riwayat()
        with st.expander(f"Riwayat versi ({len(riwayat)})"):
            if riwayat:
                st.selectbox("Pilih versi", [n for n, _ in riwayat], format_func=dict(riwayat).get, key="pilih_riwayat")
                st.button("Pulihkan versi ini", on_click=cb_pulihkan_riwayat, width="stretch")
                st.caption("Cadangan dibuat tiap 5 menit dan sebelum isian ditimpa. Disimpan 30 versi terakhir.")
            else:
                st.caption("Belum ada riwayat.")
    st.divider()
    st.button("Isi dengan data contoh", on_click=cb_muat_contoh, width="stretch")
    st.caption("Untuk mencoba hasilnya tanpa mengetik. "
               + ("Isian yang sedang kamu kerjakan akan tertimpa, jadi simpan progres dulu."
                  if MODE_WEB else "Isianmu sekarang dicadangkan dulu ke riwayat."))
    if MODE_WEB:
        with st.expander("Tentang data kamu"):
            st.markdown(tp.TENTANG_DATA_SIMPAN if SIMPAN_BROWSER else tp.TENTANG_DATA)
    st.divider()
    st.button(f"Yang baru (versi {pb.VERSI})", on_click=cb_buka_yang_baru, width="stretch")
    st.markdown(f'<div class="catatan-sisi">Dibuat oleh <b>{tp.PEMBUAT}</b></div>', unsafe_allow_html=True)

# ditaruh di pojok kanan atas lembar lewat CSS (.st-key-tombol_tema): Cara Pakai di kiri, tombol tema di kanan
with st.container(key="tombol_tema", horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
    if LINK_PANDUAN:
        st.link_button("Cara Pakai", LINK_PANDUAN, icon=":material/menu_book:")
    gelap = ss.get("mode_gelap", False)
    st.button("Ganti ke mode terang" if gelap else "Ganti ke mode gelap", key="ganti_tema",
              icon=":material/dark_mode:" if gelap else ":material/light_mode:", on_click=cb_ganti_tema)

st.markdown(tp.kop(margin, MARGIN_PANDUAN, FORMAT_DEB_SV_UGM["nama"]) + tp.watermark(), unsafe_allow_html=True)

if ss.get("_pesan"):   # pakai toast agar tata letak (dan tab yang sedang dibuka) tidak bergeser
    jenis, teks = ss.pop("_pesan")
    st.toast(teks, icon={"success": ":material/check_circle:", "warning": ":material/warning:",
                         "error": ":material/error:"}.get(jenis, ":material/info:"))

# Jendela "Yang baru": sekali per kunjungan. Selama status "cek", alur simpan otomatis masih akan
# memanggil st.rerun(), jadi jendela baru dibuka pada putaran sesudahnya.
if ss.get("_yang_baru", "belum") == "belum" and ss["_autosave_status"] != "cek":
    ss["_yang_baru"] = "buka"
if ss.get("_yang_baru") == "buka":
    jendela_yang_baru()

if ss["_autosave_status"] == "tanya":
    inf = ss.get("_autosave_info") or {}
    with st.container(border=True):
        kapan = inf.get("waktu_teks") or f"{inf.get('waktu'):%d %b %Y, %H:%M}"
        st.markdown(f"**Ada pekerjaan yang tersimpan otomatis** pada {kapan}"
                    + (f", berjudul “{inf['judul']}”" if inf.get("judul") else "")
                    + f", dengan {inf.get('kata_bab', 0)} kata di bab. Mau dilanjutkan?")
        k1, k2, _ = st.columns([1, 1, 3])
        k1.button("Lanjutkan", type="primary", on_click=cb_lanjutkan_autosave, width="stretch")
        k2.button("Mulai dari awal", on_click=cb_mulai_baru, width="stretch")

# ---------------------------------------------------------------------------
def tampil_draft():
    st.subheader("Mulai dari draft Word")
    st.caption("Sudah punya draft? Upload di sini. Setiap paragraf dibaca dan ditebak masuk ke bagian mana, "
               "lalu kamu cek hasilnya sebelum dimasukkan ke form. Belum punya draft? Lewati tab ini dan "
               "mulai dari Identitas. Draft dari Google Docs: File, Download, Microsoft Word (.docx).")
    st.file_uploader("Draft (.docx)", type=["docx"], key="upload_draft")
    st.button("Baca draft", on_click=cb_lacak_draft, type="primary")

    hasil = ss.get("_draft")
    if hasil:
        blok = hasil["blok"]
        hitung = {"hijau": 0, "kuning": 0, "merah": 0}
        for b in blok:
            b["_warna"] = warna(b) if b["id"] not in ss["_koreksi"] else "hijau"
            hitung[b["_warna"]] += 1
        st.markdown(tp.rekap_draft(hitung), unsafe_allow_html=True)

        if hasil["catatan"]:
            st.info("**Catatan dibanding panduan**\n" + "\n".join(f"- {c}" for c in hasil["catatan"]))

        with st.expander("Struktur yang terbaca dari draft"):
            romawi = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
            for i, bab in enumerate(hasil["struktur"]):
                st.markdown(f"**BAB {romawi[i] if i < 10 else i + 1} {bab['judul'].upper()}**")
                st.markdown("\n".join(f"- {i + 1}.{j + 1} {s}" for j, s in enumerate(bab["subbab"])) or "_(belum ada subbab)_")
            if hasil["lampiran"]:
                st.markdown("**Lampiran:** " + "; ".join(hasil["lampiran"]))
            st.caption("Judul bab dan subbab bisa diubah nanti di tab Bab setelah diterapkan.")

        opsi = daftar_tujuan(hasil)
        kunci_opsi = [k for k, _ in opsi]
        label_opsi = dict(opsi)
        tampil = st.radio("Tampilkan", ["Yang perlu dicek", "Semua isi"], horizontal=True)
        st.caption("Ganti pilihan di kanan bila tebakannya salah. Judul bab/subbab, judul tabel/gambar, dan baris "
                   "daftar isi tidak ditampilkan karena sudah dipakai sebagai struktur.")
        nonce = ss["_draft_nonce"]
        ditampilkan = 0
        for b in blok:
            if b.get("peran") in ("judul", "caption"):
                continue
            if tampil.startswith("Yang perlu") and b["_warna"] == "hijau":
                continue
            ditampilkan += 1
            with st.container(border=True):
                k1, k2 = st.columns([3, 2])
                with k1:
                    if b["jenis"] == "gambar":
                        st.image(hasil["gambar"][b["file"]], width=160)
                        st.caption(f"Gambar: {b.get('judul') or '(tanpa judul)'}")
                    elif b["jenis"] == "tabel":
                        st.markdown(f"**Tabel:** {b.get('judul') or '(tanpa judul)'}")
                        st.caption(" | ".join(b["baris"][0]))
                    elif b["jenis"] == "rumus":
                        st.markdown(f"**Rumus:** `{b['teks']}`")
                    else:
                        teks = b["teks"]
                        st.markdown(teks if len(teks) <= 280 else teks[:280] + "…")
                    st.markdown(tp.jejak_blok(b["_warna"], b.get("yakin", 0), b.get("alasan", "")),
                                unsafe_allow_html=True)
                with k2:
                    key = f"blk{nonce}_{b['id']}"
                    nilai = ss["_koreksi"].get(b["id"], b.get("tujuan", "belum"))
                    st.selectbox("Masukkan ke", kunci_opsi, index=kunci_opsi.index(nilai) if nilai in kunci_opsi else 0,
                                 format_func=lambda k: label_opsi[k], key=key, label_visibility="collapsed",
                                 on_change=cb_simpan_koreksi, args=(b["id"], key))
        if not ditampilkan:
            st.success("Tidak ada yang perlu dicek. Pilih “Semua isi” untuk melihat seluruhnya.")

        sisa_merah = sum(1 for b in blok if ss["_koreksi"].get(b["id"], b.get("tujuan")) == "belum")
        if sisa_merah:
            st.warning(f"{sisa_merah} bagian masih belum ditempatkan dan akan dilewati.")
        st.button("Masukkan ke form", on_click=cb_terapkan_draft, type="primary")
        st.caption("Isian di tab Identitas dan margin yang sudah kamu atur tidak ditimpa. "
                   "Setelah dimasukkan, cek penempatannya di tahap 3, tab Preview.")

# ---------------------------------------------------------------------------
def tampil_identitas():
    st.subheader("Halaman sampul")
    st.text_input("Judul TA (Bahasa Indonesia)", key="id_judul_id")
    st.text_input("Judul TA (Bahasa Inggris)", key="id_judul_en")
    c1, c2, c3 = st.columns(3)
    c1.text_input("Nama lengkap", key="id_nama")
    c2.text_input("NIM", key="id_nim")
    c3.text_input("Tahun penyelesaian", key="id_tahun")
    c1, c2 = st.columns(2)
    c1.text_input("Program studi", key="id_prodi", placeholder="mis. Sarjana Terapan Perbankan")
    c2.text_input("Dosen pembimbing (gelar lengkap)", key="id_pembimbing")

    st.subheader("Pernyataan bebas plagiasi")
    c1, c2, c3, c4 = st.columns(4)
    c1.text_input("Tahun terdaftar", key="id_tahun_terdaftar")
    c2.text_input("Fakultas/Sekolah", key="id_fakultas")
    c3.text_input("Tempat tanda tangan", key="id_tempat_ttd")
    c4.text_input("Tanggal tanda tangan", key="id_tanggal_ttd", placeholder="mis. 7 November 2026")

    st.subheader("Halaman pengesahan")
    st.text_input("Tanggal ujian", key="pg_tanggal_ujian", placeholder="mis. 20 November 2026")
    c1, c2 = st.columns(2)
    c1.text_input("Penguji I / Ketua Penguji", key="pg_ketua_nama")
    c2.text_input("NIP/NIKA Penguji I", key="pg_ketua_nip")
    c1, c2 = st.columns(2)
    c1.text_input("Penguji II / Sekretaris Penguji / Dosen Pembimbing", value=ss.get("id_pembimbing", ""), disabled=True,
                  placeholder="Isi Dosen pembimbing di Halaman sampul",
                  help="Penguji II adalah dosen pembimbing. Namanya diambil dari isian Dosen pembimbing di Halaman sampul.")
    c2.text_input("NIP/NIKA Penguji II", key="pg_pembimbing_nip")
    c1, c2 = st.columns(2)
    c1.text_input("Penguji III / Anggota Penguji", key="pg_anggota_nama")
    c2.text_input("NIP/NIKA Penguji III", key="pg_anggota_nip")
    st.caption("Nama Penguji II mengikuti isian Dosen pembimbing di Halaman sampul, jadi cukup diubah di sana.")
    st.text_input("Jabatan yang mengetahui", key="pg_mengetahui_jabatan",
                  placeholder="Kosongkan untuk “Ketua Program Studi <prodi>”")
    st.caption("Isi “Ketua Departemen Ekonomika dan Bisnis” bila pembimbingmu adalah Ketua Program Studi.")
    c1, c2 = st.columns(2)
    c1.text_input("Nama yang mengetahui", key="pg_mengetahui_nama")
    c2.text_input("NIP/NIKA yang mengetahui", key="pg_mengetahui_nip")

# ---------------------------------------------------------------------------
def tampil_awal():
    st.subheader("Kata pengantar")
    st.text_area("Kata pengantar", key="kata_pengantar", height=200, label_visibility="collapsed",
                 placeholder="Satu baris = satu paragraf.")
    st.subheader("Intisari dan abstract")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.text_area("Intisari (Bahasa Indonesia, maks. 250 kata)", key="intisari", height=240)
        n = hitung_kata(ss["intisari"])
        (st.error if n > 250 else st.caption)(f"{n} dari 250 kata" + (". Kurangi supaya sesuai panduan." if n > 250 else ""))
        st.text_input("Kata kunci (pisahkan dengan koma)", key="kata_kunci")
        if ss["kata_kunci"]:
            st.caption(f"Diurutkan abjad: {urutkan_kata_kunci(ss['kata_kunci'])}")
    with c2:
        st.text_area("Abstract (Bahasa Inggris, maks. 250 kata)", key="abstract", height=240)
        n = hitung_kata(ss["abstract"])
        (st.error if n > 250 else st.caption)(f"{n} dari 250 kata" + (". Kurangi supaya sesuai panduan." if n > 250 else ""))
        st.text_input("Keywords (pisahkan dengan koma)", key="keywords")
        if ss["keywords"]:
            st.caption(f"Diurutkan abjad: {urutkan_kata_kunci(ss['keywords'])}")
    st.subheader("Daftar istilah")
    st.text_area("Daftar istilah (opsional)", key="istilah", height=120, label_visibility="collapsed",
                 placeholder="istilah: arti")
    st.caption("Opsional. Satu istilah per baris dengan format `istilah: arti`. Diurutkan abjad otomatis.")

# ---------------------------------------------------------------------------
def tampil_bab():
    with st.expander("Kerangka laporan", expanded=False):
        kerangka_laporan()
    with st.expander("Cara menulis isi dan penanda khusus", expanded=False):
        st.markdown("""
- **Satu baris = satu paragraf.** Paragraf pertama setelah judul otomatis rata kiri, berikutnya menjorok 1,25 cm.
- Sub-subbab: pakai tombol **Tambah sub-subbab** di bawah kotak isi, atau ketik `### Judul`. Nomornya otomatis (mis. 1.1.1)
- `1. teks`, `a. teks`, `(1) teks` untuk perincian tingkat 1, 2, dan 3
- `*kata*` untuk huruf *miring* (istilah asing), `**kata**` untuk huruf **tebal**
- `CO_{2}` untuk subskrip dan `m^{2}` untuk superskrip di tengah kalimat
- Gambar: cara termudah pakai tombol **Tambah gambar** di bawah kotak isi subbab. Pilih filenya, isi judul, pilih letaknya, lalu penandanya ditulis otomatis. Penanda manual tetap bisa dipakai: `[[GAMBAR: nama_file.png | Judul Gambar | Sumber | lebar_cm]]`
- **Atur susunan** menampilkan isi subbab sebagai daftar blok: gambar, tabel, dan rumus bisa dinaikkan atau diturunkan, dan gambar bisa diubah judul, sumber, lebar, atau filenya
- Tabel (baris pertama = header, kolom dipisah `|`):
```
[[TABEL: Judul Tabel | Sumber]]
Tahun | Jumlah
2024 | 150
[[/TABEL]]
```
- Rumus: `[[RUMUS: Y = a + bX]]`, bernomor (1), (2), dan seterusnya di kanan. Di file Word rumusnya jadi Equation asli yang bisa diedit. Penulisan yang dikenali:
  - `Y_{it}` dan `X^{2}` untuk subskrip dan superskrip, `\\frac{a}{b}` untuk pecahan, `\\sqrt{x}` untuk akar
  - `\\sum_{i=1}^{n} X_i` untuk sigma, `\\alpha`, `\\beta`, `\\varepsilon` untuk huruf Yunani (atau ketik langsung α, β, ε)
  - `\\bar{X}` dan `\\hat{\\beta}` untuk garis dan topi di atas huruf, `\\times`, `<=`, `>=`, `!=` untuk tanda
  - `\\text{Laba Bersih}` untuk kata biasa yang spasinya harus tetap
- Tabel dari Excel atau CSV: pakai **Sisipkan tabel dari Excel/CSV** di bawah, hasilnya penanda tabel yang sama
- Rujukan silang: beri label berawalan `#` di ujung penanda, lalu tulis `[[REF: #label]]` di kalimat:
```
[[TABEL: Hasil Uji Regresi | Data primer | #regresi]]
...
[[/TABEL]]
Hasil uji ditunjukkan pada [[REF: #regresi]].
```
  Kalimat itu menjadi "Hasil uji ditunjukkan pada Tabel 4.2." dan nomornya ikut berubah bila urutan isi berubah. Gambar otomatis berlabel nama filenya tanpa ekstensi (`grafik.png` menjadi `#grafik`). Rumus: `[[RUMUS: Y = a + bX | #model]]` dirujuk sebagai "Persamaan (1)".

Nama dan urutan subbab serta sub-subbab bisa diatur di panel **Kerangka laporan** di atas; daftar isi mengikuti.

Nomor tabel dan gambar (Tabel 3.1., Gambar 4.2.) dihitung otomatis per bab. Sumber boleh dikosongkan bila hasil olahan sendiri.

Kutipan seperti `(Santoso, 2021)` atau `Santoso dan Putri (2021)`, termasuk di kolom Sumber gambar dan tabel, dicocokkan dengan daftar pustaka. Hasilnya ada di tab Preview dan tab Pustaka & lampiran.
""")
    with st.expander("Sisipkan tabel dari Excel/CSV"):
        st.caption("Upload file .xlsx atau .csv, pilih barisnya, lalu tabelnya ditulis sebagai penanda [[TABEL]] di "
                   "akhir subbab yang kamu pilih. Setelah itu masih bisa disunting seperti tabel yang diketik sendiri.")
        st.file_uploader("File Excel (.xlsx) atau CSV", type=["xlsx", "csv"], key="upload_tabel")
        st.button("Baca file tabel", on_click=cb_baca_tabel)
        lembar = ss.get("_tabel_lembar")
        if lembar:
            nonce = ss["_tabel_nonce"]
            nama_sheet = (st.selectbox("Sheet", list(lembar), key=f"tabel_sheet{nonce}") if len(lembar) > 1
                          else next(iter(lembar)))
            baris_tabel = tbi.rapikan(lembar[nama_sheet])
            if not baris_tabel:
                st.caption("Sheet ini kosong.")
            else:
                n_baris = len(baris_tabel)
                c1, c2 = st.columns(2)
                awal = c1.number_input("Baris awal (menjadi header tabel)", 1, n_baris, 1,
                                       key=f"tabel_awal{nonce}_{nama_sheet}")
                akhir = c2.number_input("Baris akhir", 1, n_baris, n_baris, key=f"tabel_akhir{nonce}_{nama_sheet}")
                judul_tabel = st.text_input("Judul tabel", key="tabel_judul", placeholder="mis. Statistik Deskriptif")
                sumber_tabel = st.text_input("Sumber (kosongkan bila hasil olahan sendiri)", key="tabel_sumber")
                tujuan = [f"{i + 1}.{j + 1} {ss.get(f'bab{i}_s{j}_judul', '')}".strip() for i, j in daftar_subbab()]
                st.selectbox("Sisipkan ke subbab", tujuan, key="tabel_tujuan")
                ss.setdefault("tabel_koma", True)
                koma = st.checkbox("Pakai koma untuk desimal", key="tabel_koma")
                dipilih = baris_tabel[int(awal) - 1: int(akhir)]
                pratinjau = tbi.format_tabel(dipilih, koma)
                if not pratinjau:
                    st.warning("Rentang yang dipilih kosong. Baris akhir harus sama atau sesudah baris awal.")
                    ss["_tabel_siap"] = None
                else:
                    st.dataframe(pratinjau, hide_index=True)
                    st.caption(f"{len(pratinjau)} baris, {len(pratinjau[0])} kolom. Baris paling atas menjadi header.")
                    for p in tbi.peringatan_ukuran(dipilih):
                        st.warning(p)
                    ss["_tabel_siap"] = tbi.ke_penanda(dipilih, judul_tabel, sumber_tabel, koma)
                st.button("Sisipkan ke subbab", type="primary", on_click=cb_sisipkan_tabel,
                          disabled=not (ss.get("_tabel_siap") and judul_tabel.strip()))
                if not judul_tabel.strip():
                    st.caption("Isi judul tabel dulu. Nomornya (mis. Tabel 4.2) dihitung otomatis.")

    for i in range(ss["jml_bab"]):
        romawi = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][i] if i < 10 else str(i + 1)
        with st.expander(f"BAB {romawi}  {ss.get(f'bab{i}_judul', '').upper()}", expanded=(i == 0)):
            st.text_input("Judul bab", key=f"bab{i}_judul")
            for j in range(ss[f"bab{i}_n"]):
                st.text_input(f"Subbab {i + 1}.{j + 1}", key=f"bab{i}_s{j}_judul", placeholder="Judul subbab")
                st.text_area("Isi", key=f"bab{i}_s{j}_isi", height=180, label_visibility="collapsed",
                             placeholder="Tulis atau tempel isi subbab di sini")
                alat_subbab(i, j)
            st.button("Tambah subbab", key=f"tambah_sub{i}", on_click=cb_tambah_sub, args=(i,))
    baris = st.container(horizontal=True)
    baris.button("Tambah bab", on_click=cb_tambah_bab)
    baris.button("Hapus bab terakhir", on_click=cb_hapus_bab)

# ---------------------------------------------------------------------------
def tampil_gambar():
    st.subheader("Logo UGM untuk sampul")
    st.caption("Gunakan file logo resmi (PNG/JPG). Ukurannya di sampul diatur otomatis menjadi 5,5 × 5,71 cm.")
    logo = st.file_uploader("Logo", type=["png", "jpg", "jpeg"], key="upload_logo")
    if logo:
        st.image(logo, width=120)
    elif ss.get("_logo_simpan"):
        st.image(ss["_logo_simpan"], width=120)
        st.caption("Logo dari pekerjaan tersimpan. Upload ulang hanya bila ingin mengganti.")
    st.subheader("Gambar untuk isi bab dan lampiran")
    st.file_uploader("Gambar (bisa banyak sekaligus)", type=["png", "jpg", "jpeg"],
                                 accept_multiple_files=True, key="upload_gambar")
    st.caption("Gambar juga bisa ditambahkan langsung dari subbab: tahap 1, tab Bab, tombol Tambah gambar.")
    semua = kumpulkan_gambar()
    pakai = si.pemakaian_gambar(kumpulkan_data())
    if semua:
        st.markdown(f"**{len(semua)} gambar tersimpan**")
        kolom = st.columns(4)
        for n, nama in enumerate(sorted(semua)):
            with kolom[n % 4]:
                st.image(semua[nama], width="stretch")
                st.code(nama, language=None)
                tempat = pakai.get(nama)
                st.caption("Dipakai di " + ", ".join(t if t.startswith("Lampiran") else f"subbab {t}"
                                                     for t in tempat) if tempat else "Belum dipakai")

# ---------------------------------------------------------------------------
def tampil_pustaka():
    nama_gambar = sorted(set(kumpulkan_gambar()))
    st.subheader("Daftar pustaka")
    st.text_area("Daftar pustaka", key="daftar_pustaka", height=260, label_visibility="collapsed",
                 placeholder="Tempel dari Mendeley/Zotero, satu referensi per baris.")
    n_ref = len([b for b in ss["daftar_pustaka"].splitlines() if b.strip()])
    (st.warning if 0 < n_ref < 10 else st.caption)(
        f"{n_ref} referensi. Panduan meminta minimal 10 artikel jurnal. "
        "Urutan abjad diatur otomatis; pakai `*judul*` untuk huruf miring.")

    cek_sitasi = sitasi.periksa(kumpulkan_data())
    if cek_sitasi["ada_isi"] and (cek_sitasi["jumlah"] or n_ref):
        n_tanpa, n_tidak = len(cek_sitasi["tanpa_pustaka"]), len(cek_sitasi["tidak_dikutip"])
        ringkas = (f"Cek sitasi: {cek_sitasi['cocok']} kutipan cocok, {n_tanpa} tanpa pustaka, "
                   f"{n_tidak} entri tidak dikutip.")
        if n_tanpa or n_tidak:
            with st.expander(ringkas):
                if n_tanpa:
                    st.markdown("**Kutipan yang tidak ada di daftar pustaka**\n" + "\n".join(
                        f"- {k['kutipan']} di {k['lokasi']}" for k in cek_sitasi["tanpa_pustaka"]))
                if n_tidak:
                    st.markdown("**Entri yang tidak pernah dikutip di isi bab**\n" + "\n".join(
                        f"- {t['baris']}" for t in cek_sitasi["tidak_dikutip"]))
                st.caption("Yang dicek: kutipan di isi bab dan kolom Sumber pada gambar dan tabel. "
                           "Aplikasi hanya melapor, isi bab dan daftar pustaka tidak diubah.")
        else:
            st.caption(ringkas)

    st.subheader("Tambah referensi")
    st.caption("Upload PDF jurnal atau tempel DOI-nya, dan rinciannya diisi otomatis dari basis data Crossref lalu "
               "disusun dengan gaya APA edisi 7. Sumber tanpa DOI (buku, jurnal lokal, halaman web) bisa diisi sendiri. "
               "PDF hanya dibaca untuk mencari DOI dan tidak disimpan.")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.file_uploader("PDF artikel jurnal", type=["pdf"], key="upload_ref_pdf")
        st.button("Baca PDF", on_click=cb_baca_pdf_ref)
    with c2:
        st.text_input("Atau tempel DOI", key="rf_doi", placeholder="mis. 10.1257/jel.52.1.5")
        st.button("Cari DOI", on_click=cb_cari_doi_ref)

    with st.container(border=True):
        c1, c2 = st.columns([2, 1])
        c1.selectbox("Jenis sumber", pst.JENIS, key="rf_jenis")
        c2.text_input("Tahun", key="rf_tahun", placeholder="mis. 2014")
        jenis_ref = ss.get("rf_jenis", pst.JENIS[0])
        st.text_area("Penulis (satu per baris)", key="rf_penulis", height=100,
                     placeholder="Nama belakang, Nama depan\nmis. Lusardi, Annamaria")
        st.checkbox("Penulisnya lembaga atau instansi (ditulis apa adanya)", key="rf_lembaga")
        st.text_input("Judul", key="rf_judul")
        if jenis_ref == "Artikel jurnal":
            st.text_input("Nama jurnal", key="rf_wadah")
            c1, c2, c3 = st.columns(3)
            c1.text_input("Volume", key="rf_volume")
            c2.text_input("Nomor", key="rf_nomor")
            c3.text_input("Halaman", key="rf_halaman", placeholder="mis. 5-44")
            st.text_input("DOI atau tautan", key="rf_tautan")
        elif jenis_ref == "Buku":
            st.text_input("Penerbit", key="rf_wadah")
            st.text_input("DOI atau tautan (opsional)", key="rf_tautan")
        else:
            st.text_input("Nama situs atau lembaga penerbit", key="rf_wadah")
            st.text_input("Alamat web", key="rf_tautan", placeholder="https://")

        isian_ref = ref_sekarang()
        if any(str(isian_ref[k]).strip() for k in ("penulis", "judul", "wadah")):
            st.markdown(tp.pratinjau_ref(pst.format_apa(isian_ref), pst.kurang(isian_ref)), unsafe_allow_html=True)
        c1, c2, _ = st.columns([1.6, 1, 2.4])
        c1.button("Tambahkan ke daftar pustaka", type="primary", on_click=cb_tambah_ref)
        c2.button("Kosongkan", on_click=cb_kosongkan_ref)
    st.caption("Periksa huruf besar-kecil judul dan nama penulis sebelum menambahkan; data dari Crossref tidak selalu "
               "rapi. Setelah ditambahkan, barisnya masih bisa kamu sunting langsung di kotak Daftar pustaka.")

    st.subheader("Impor dari Zotero atau Mendeley")
    st.caption("Ekspor referensimu ke file .bib atau .ris, lalu upload di sini. Zotero: klik kanan koleksi, Export "
               "Collection, pilih BibTeX. Mendeley: pilih referensinya, File, Export, pilih BibTeX atau RIS.")
    st.file_uploader("Impor dari Zotero/Mendeley (.bib atau .ris)", type=["bib", "ris"], key="upload_impor_ref")
    st.button("Baca file referensi", on_click=cb_baca_impor_ref)
    impor = ss.get("_impor_ref")
    if impor:
        sudah_ada = {b.strip() for b in ss["daftar_pustaka"].splitlines() if b.strip()}
        st.markdown(f"**{len(impor)} referensi terbaca.** Hilangkan centang pada yang tidak mau dipakai.")
        for i, isian in enumerate(impor):
            baris = pst.format_apa(isian)
            ganda, kurang = baris in sudah_ada, pst.kurang(isian)
            st.checkbox(baris, value=not ganda, key=f"impor{ss['_impor_nonce']}_{i}", disabled=ganda)
            if ganda:
                st.caption("Sudah ada di daftar pustaka, jadi tidak ditambahkan lagi.")
            elif kurang:
                st.caption(f"Belum lengkap: {', '.join(kurang)}. Bisa dilengkapi nanti di kotak Daftar pustaka.")
        for p in ss.get("_impor_peringatan", []):
            st.warning(p)
        c1, c2, _ = st.columns([1.6, 1, 2.4])
        c1.button("Tambahkan yang dicentang", type="primary", on_click=cb_tambah_impor_ref)
        c2.button("Batal", key="batal_impor_ref", on_click=cb_batal_impor_ref)
    elif ss.get("_impor_peringatan"):
        for p in ss["_impor_peringatan"]:
            st.warning(p)

    st.subheader("Lampiran")
    if not ss["jml_lampiran"]:
        st.caption("Belum ada lampiran. Tambahkan bila laporanmu punya kuesioner, data mentah, atau dokumentasi.")
    for k in range(ss["jml_lampiran"]):
        with st.container(border=True):
            st.text_input(f"Judul lampiran {k + 1}", key=f"lamp{k}_judul")
            st.text_area("Keterangan atau isi (opsional)", key=f"lamp{k}_isi", height=100)
            pilihan = [""] + nama_gambar
            if ss.get(f"lamp{k}_gambar") and ss[f"lamp{k}_gambar"] not in pilihan:
                pilihan.append(ss[f"lamp{k}_gambar"])
            st.selectbox("Gambar lampiran (opsional, upload di tab Gambar & logo)", pilihan, key=f"lamp{k}_gambar")
    c1, c2, _ = st.columns([1.1, 1.5, 3])
    c1.button("Tambah lampiran", on_click=cb_tambah_lampiran)
    c2.button("Hapus lampiran terakhir", on_click=cb_hapus_lampiran)

# ---------------------------------------------------------------------------
def tampil_format():
    global margin, margin_beda   # dipakai juga oleh Preview dan Buat file
    kol_isian, kol_diagram = st.columns([5, 4], gap="large")
    with kol_isian:
        st.subheader("Margin halaman")
        st.caption("Bawaannya mengikuti panduan. Ubah di sini bila prodi atau pembimbing meminta ukuran lain; "
                   "Preview dan file Word langsung mengikuti, dan ukurannya ikut tersimpan di file progres.")
        c1, c2 = st.columns(2)
        batas = dict(min_value=MARGIN_MIN_CM, max_value=MARGIN_MAX_CM, step=0.1, format="%.2f")
        c1.number_input("Atas (cm)", key="mg_atas", **batas)
        c2.number_input("Bawah (cm)", key="mg_bawah", **batas)
        c1.number_input("Kiri (cm)", key="mg_kiri", **batas)
        c2.number_input("Kanan (cm)", key="mg_kanan", **batas)
        st.caption(f"Rentang {tp.angka(MARGIN_MIN_CM)} sampai {tp.angka(MARGIN_MAX_CM)} cm per sisi. "
                   "Sisi kiri biasanya paling lebar karena dipakai untuk jilid.")
        margin = margin_sekarang()
        margin_beda = any(abs(margin[s] - MARGIN_PANDUAN[s]) > 1e-9 for s in SISI_MARGIN)
        if margin_beda:
            st.markdown(f'<div class="beda-panduan">Margin ini berbeda dari panduan '
                        f'({tp.ringkas_margin(MARGIN_PANDUAN)}). Pastikan memang diminta prodi atau pembimbing.</div>',
                        unsafe_allow_html=True)
            st.button("Kembalikan ke margin panduan", on_click=cb_margin_panduan)
        else:
            st.markdown('<div class="sesuai-panduan">Sesuai panduan.</div>', unsafe_allow_html=True)
        st.subheader("Paragraf dan tabel")
        c1, c2 = st.columns(2)
        c1.number_input("Jarak antarparagraf (pt)", key="mg_jarak_paragraf_pt", min_value=0.0, max_value=12.0,
                        step=1.0, format="%.0f")
        c2.number_input("Ukuran huruf tabel (pt)", key="mg_huruf_tabel_pt", min_value=9.0, max_value=12.0,
                        step=1.0, format="%.0f")
        st.caption("Panduan tidak meminta jarak antarparagraf. Pergantian paragraf ditandai indentasi 1,25 cm, "
                   "jadi bawaannya 0 pt. Isi 6 pt bila pembimbing ingin paragraf lebih renggang. Untuk tabel yang "
                   "kolomnya banyak, huruf 10 atau 11 pt membuat kata panjang tidak terpenggal.")
        if tambahan_beda():
            st.button("Kembalikan ke bawaan panduan", on_click=cb_tambahan_panduan)
        st.subheader("Yang tidak berubah")
        st.caption("Kertas A4, Times New Roman 12 untuk naskah, spasi 1,5, paragraf menjorok 1,25 cm, dan penomoran "
                   "halaman tetap mengikuti panduan. Lebar gambar dan titik-titik daftar isi menyesuaikan bidang teks. "
                   "Lebar kolom tabel diatur otomatis menurut isinya, dan tabel tidak pernah melewati margin.")
    with kol_diagram:
        fmt_kini = format_dari({"format": {f"margin_{s}_cm": v for s, v in margin.items()}})
        st.markdown(tp.diagram_margin(margin, MARGIN_PANDUAN, fmt_kini["kertas_lebar_cm"], fmt_kini["kertas_tinggi_cm"],
                                      jarak_footer_cm(fmt_kini)), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
def tampil_preview():
    data_prev = kumpulkan_data()
    gambar_prev = kumpulkan_gambar()
    struktur, cek = kerangka(data_prev, gambar_prev)
    if cek:
        with st.expander(f"{len(cek)} hal perlu diperhatikan", expanded=False):
            st.markdown("\n".join(f"- {c}" for c in cek))
    else:
        st.success("Tidak ada masalah yang terdeteksi.")

    mode = st.radio("Tampilan", ["Kerangka", "Tampilan halaman"], horizontal=True, key="mode_preview")
    if mode == "Kerangka":
        st.caption("Ringkasan isi setiap subbab, lengkap dengan nomor tabel dan gambar seperti di hasil akhir.")
        st.markdown("".join(tp.kerangka_bab(bab) for bab in struktur), unsafe_allow_html=True)
    else:
        ss.setdefault("zoom_preview", 70)   # nilai awal lewat session_state, karena kunci ini dijaga jaga_isian()
        zoom = st.slider("Perbesaran", 40, 100, step=5, format="%d%%", key="zoom_preview")
        st.caption(f"Tiruan lembar A4 dengan margin {tp.ringkas_margin(margin)}, serta font, spasi, dan penomoran "
                   "yang sama dengan file Word. Garis putus-putus adalah batas margin, tulisan merah berarti belum "
                   "diisi. Pemotongan halaman dan nomor halaman yang pasti baru dihitung oleh Word.")
        logo_prev = ambil_logo()
        html_prev = halaman_html(data_prev, gambar_prev, logo_prev, zoom=zoom / 100,
                                 gelap=ss.get("mode_gelap", False))
        if hasattr(st, "iframe"):
            st.iframe(html_prev, height=1100)
        else:  # Streamlit versi lama
            import streamlit.components.v1 as components
            components.html(html_prev, height=1100, scrolling=True)

# ---------------------------------------------------------------------------
def tampil_periksa_tulisan():
    st.subheader("Periksa tulisan")
    data = kumpulkan_data()
    temuan = ptl.cari_tidak_baku(data, ss["abaikan_kata"])
    ejaan = ptl.periksa_ejaan(data, ss["abaikan_kata"])
    typo, asing = ejaan["typo"], ejaan["asing"]
    if temuan or typo or asing:
        st.markdown(f"**{len(temuan)} kata tidak baku**, **{len(typo)} kemungkinan typo**, dan "
                    f"**{len(asing)} istilah asing belum miring**.")
    else:
        st.success("Tidak ada kata tidak baku, kemungkinan typo, atau istilah asing belum miring yang ditemukan.")
    st.caption("Yang diperiksa: judul, kata pengantar, intisari, dan isi bab. Kutipan langsung, kutipan (Nama, tahun), "
               "teks miring, abstract, dan daftar pustaka tidak diperiksa. Pemeriksaan berjalan di aplikasi ini saja, "
               "tanpa AI dan tanpa mengirim tulisanmu ke mana pun.")

    st.subheader(f"Kata tidak baku ({len(temuan)})")
    st.caption("Kata di daftar kata tidak baku aplikasi ini (disusun mengikuti KBBI), termasuk bentuk berimbuhannya.")
    for t in temuan:
        with st.container(border=True):
            k1, k2, k3 = st.columns([4, 1.2, 1])
            with k1:
                st.markdown(f"**{t['kata']}** sebaiknya **{t['saran']}**, {t['jumlah']} kali")
                baris_lokasi(t)
            k2.button("Ganti semua", key=f"ganti_{t['kata']}", on_click=cb_ganti_kata, args=(t["kata"], t["saran"]),
                      width="stretch")
            k3.button("Abaikan", key=f"abaikan_{t['kata']}", on_click=cb_abaikan_kata, args=(t["kata"],),
                      width="stretch")

    st.subheader(f"Kemungkinan typo ({len(typo)})")
    st.caption("Kata yang tidak ada di kamus bahasa Indonesia. Ini kemungkinan, bukan kepastian: nama, istilah teknis, "
               "dan kata baru bisa ikut tertangkap. Abaikan yang memang benar.")
    n_tampil = ss.get("_typo_tampil", TYPO_PER_HALAMAN)
    for t in typo[:n_tampil]:
        with st.container(border=True):
            k1, k2 = st.columns([4, 1])
            with k1:
                st.markdown(f"**{t['kata']}**, {t['jumlah']} kali")
                baris_lokasi(t)
                saran = ptl.saran_ejaan(t["kata"])
                if saran:
                    kolom = st.columns(len(saran) + 1)
                    kolom[0].caption("Ganti dengan:")
                    for kol, s_ejaan in zip(kolom[1:], saran):
                        kol.button(s_ejaan, key=f"typo_{t['kata']}_{s_ejaan}", on_click=cb_ganti_kata,
                                   args=(t["kata"], s_ejaan), width="stretch")
                else:
                    st.caption("Tidak ada saran ejaan. Betulkan langsung di isi bab, atau abaikan.")
            k2.button("Abaikan", key=f"abaikan_{t['kata']}", on_click=cb_abaikan_kata, args=(t["kata"],),
                      width="stretch")
    if len(typo) > n_tampil:
        st.button(f"Tampilkan {min(TYPO_PER_HALAMAN, len(typo) - n_tampil)} berikutnya", on_click=cb_lebih_banyak_typo)

    st.subheader(f"Istilah asing belum miring ({len(asing)})")
    st.caption("Kata yang ada di kamus bahasa Inggris tetapi tidak di kamus bahasa Indonesia. Panduan meminta istilah "
               "asing ditulis miring.")
    for t in asing:
        with st.container(border=True):
            k1, k2, k3 = st.columns([4, 1.2, 1])
            with k1:
                st.markdown(f"**{t['kata']}**, {t['jumlah']} kali")
                baris_lokasi(t)
            k2.button("Jadikan miring", key=f"miring_{t['kata']}", on_click=cb_miringkan_kata, args=(t["kata"],),
                      width="stretch")
            k3.button("Abaikan", key=f"abaikan_{t['kata']}", on_click=cb_abaikan_kata, args=(t["kata"],),
                      width="stretch")

    if ss["abaikan_kata"]:
        st.subheader("Kata yang diabaikan")
        st.caption("Kata ini tidak ditandai lagi. Daftarnya ikut tersimpan di simpan otomatis dan file progres.")
        for kata in ss["abaikan_kata"]:
            k1, k2, _ = st.columns([2, 1.2, 3])
            k1.markdown(kata)
            k2.button("Kembalikan", key=f"kembalikan_{kata}", on_click=cb_kembalikan_kata, args=(kata,),
                      width="stretch")


def tampil_buat_file():
    st.subheader("Buat file Word")
    st.caption(f"Dibuat dengan margin {tp.ringkas_margin(margin)}"
               + (" (disesuaikan dari panduan)." if margin_beda else " (sesuai panduan)."))
    _, kalimat_tulisan = ptl.ringkasan(kumpulkan_data(), ss["abaikan_kata"])
    if kalimat_tulisan:
        st.info(kalimat_tulisan.replace("Lihat tab Periksa tulisan.", "Lihat tab Periksa tulisan di tahap 3.")
                + " Kamu tetap bisa membuat filenya sekarang.")
    if st.button("Buat file Word", type="primary"):
        data = kumpulkan_data()
        gambar = kumpulkan_gambar()
        logo_bytes = ambil_logo()
        try:
            hasil, peringatan = buat_dokumen(data, gambar, logo_bytes)
            ss["_hasil"] = hasil
            ss["_peringatan"] = peringatan
        except Exception as e:
            ss.pop("_hasil", None)
            st.error(f"File Word gagal dibuat: {e}")
        ss.pop("_hasil_pdf", None)   # PDF lama tidak lagi cocok dengan file Word yang baru
    if ss.get("_hasil"):
        st.success("File Word sudah dibuat. Buat ulang setiap kali isian atau margin berubah.")
        if MODE_WEB:
            st.caption("Simpan juga progresmu (.json) dari sisi kiri supaya bisa direvisi lagi nanti.")
        for w in ss.get("_peringatan", []):
            st.warning(w)
        nama_file = (ss.get("id_nim") or "laporan").replace("/", "_")
        st.download_button("Unduh .docx", data=ss["_hasil"], file_name=f"TA_{nama_file}.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        if epdf.tersedia():
            st.subheader("PDF pratinjau")
            st.caption("Untuk dikirim ke pembimbing tanpa membuka Word dulu. Pemotongan halaman bisa sedikit berbeda "
                       "dari Word, jadi untuk pengumpulan resmi simpan PDF dari Word.")
            if st.button("Buat PDF pratinjau"):
                docx_bytes = ss["_hasil"] if isinstance(ss["_hasil"], bytes) else ss["_hasil"].getvalue()
                try:
                    with st.spinner("Membuat PDF, biasanya kurang dari satu menit."):
                        ss["_hasil_pdf"] = epdf.ke_pdf(docx_bytes)
                except epdf.GagalPdf as e:
                    ss.pop("_hasil_pdf", None)
                    st.error(str(e))
            if ss.get("_hasil_pdf"):
                st.download_button("Unduh PDF", data=ss["_hasil_pdf"], file_name=f"TA_{nama_file}.pdf",
                                   mime="application/pdf")
    st.subheader("Setelah file dibuka di Word")
    st.markdown("""
Daftar isi, daftar tabel, daftar gambar, dan daftar lampiran perlu diisi sekali di Word supaya nomor halamannya benar.

1. Tunggu sampai file selesai dimuat (jumlah halaman di pojok kiri bawah berhenti berubah).
2. Di halaman Daftar Isi, klik kanan di tulisan *Daftar belum terisi*, lalu pilih **Update Field**.
3. Ulangi di halaman Daftar Tabel, Daftar Gambar, dan Daftar Lampiran.
4. Simpan file. Bila nanti isi laporan bergeser, ulangi langkah 2, lalu pilih **Update entire table**.

Cara cepat mengisi semua daftar sekaligus: tekan **Ctrl + A** lalu **F9** di Windows. Di MacBook, tekan
**Cmd + A**, lalu tahan **fn** dan tekan tombol **⏭** di baris paling atas (itulah F9). Di MacBook dengan
Touch Bar, tahan **fn** sampai Touch Bar menampilkan F1 sampai F12, lalu sentuh **F9**.
""")


# ---------------------------------------------------------------------------
# Navigasi: empat tahap, dan hanya tab milik tahap aktif yang dijalankan
# ---------------------------------------------------------------------------
TAHAP = {"isi": "1. Isi laporan", "bahan": "2. Bahan pendukung", "periksa": "3. Periksa", "buat": "4. Buat file"}
TAB_TAHAP = {
    "isi": [("Draft", tampil_draft), ("Identitas", tampil_identitas), ("Bagian awal", tampil_awal),
            ("Bab", tampil_bab)],
    "bahan": [("Pustaka & lampiran", tampil_pustaka), ("Gambar & logo", tampil_gambar)],
    "periksa": [("Format halaman", tampil_format), ("Preview", tampil_preview),
                ("Periksa tulisan", tampil_periksa_tulisan)],
}


# Nilai bawaan hanya diberikan selagi "tahap" belum ada di session_state. Kalau "tahap" pernah diisi lewat kode,
# memberi default lagi membuat Streamlit menulis peringatan di log.
opsi_tahap = {} if "tahap" in ss else {"default": "isi"}
try:   # Streamlit baru: tahap tersimpan di alamat (?tahap=...), jadi tetap terpilih saat halaman dimuat ulang
    tahap = st.segmented_control("Tahap pengerjaan", list(TAHAP), format_func=TAHAP.get, key="tahap",
                                 required=True, bind="query-params", label_visibility="collapsed", **opsi_tahap)
except TypeError:
    tahap = st.segmented_control("Tahap pengerjaan", list(TAHAP), format_func=TAHAP.get, key="tahap",
                                 label_visibility="collapsed", **opsi_tahap)
tahap = tahap or "isi"

if tahap in TAB_TAHAP:
    nama_tab = [nama for nama, _ in TAB_TAHAP[tahap]]
    try:   # Streamlit baru: ingat tab yang sedang dibuka saat halaman dimuat ulang
        wadah_tab = st.tabs(nama_tab, key=f"tab_{tahap}")
    except TypeError:
        wadah_tab = st.tabs(nama_tab)
    for wadah, (_, tampil) in zip(wadah_tab, TAB_TAHAP[tahap]):
        with wadah:
            tampil()
else:
    tampil_buat_file()

# ---------------------------------------------------------------------------
# Autosave: dijalankan di akhir setiap interaksi, hanya bila ada perubahan
# ---------------------------------------------------------------------------
if not MODE_WEB and ss["_autosave_status"] == "aktif" and ss.get("autosave_on", True):
    data_as = kumpulkan_data()
    gambar_as = kumpulkan_gambar()
    logo_as = ambil_logo()
    jejak = asv.sidik({"d": data_as, "g": sorted((k, len(v)) for k, v in gambar_as.items()),
                       "l": len(logo_as or b"")})
    if jejak != ss.get("_autosave_sidik"):
        try:
            ss["_autosave_waktu"] = asv.simpan(data_as, gambar_as, logo_as)
            ss["_autosave_sidik"] = jejak
        except Exception as e:
            if not ss.get("_autosave_gagal"):
                st.toast(f"Simpan otomatis gagal: {e}. Gunakan Simpan progres manual.", icon=":material/error:")
            ss["_autosave_gagal"] = True

if SIMPAN_BROWSER:
    status_as = ss["_autosave_status"]
    perintah = {"minta": ss.get("_sb_minta", 0), "hapus": ss.get("_sb_hapus", 0)}
    if not ss.get("autosave_on", True):
        perintah["mati"] = True
    elif status_as == "aktif":
        data_as = kumpulkan_data()
        gambar_as = kumpulkan_gambar()
        logo_as = ambil_logo()
        sidik_gambar = sidik_isi({"g": sorted((k, len(v)) for k, v in gambar_as.items()), "l": len(logo_as or b"")})
        jejak = sidik_isi({"d": data_as, "g": sidik_gambar})
        if jejak != ss.get("_autosave_sidik") and not (isian_kosong(data_as) and not gambar_as and not logo_as):
            n_kata = sum(hitung_kata(s["isi"]) for b in data_as["bab"] for s in b["subbab"])
            perintah.update(simpan=True, sidik=jejak, isian=data_as,
                            info={"judul": data_as["identitas"].get("judul_id", ""), "kata_bab": n_kata})
            if sidik_gambar != ss.get("_autosave_sidik_gambar"):   # gambar hanya dikirim bila berubah
                perintah["gambar"] = {nama: sb.ke_b64(isi) for nama, isi in gambar_as.items()}
                perintah["logo"] = sb.ke_b64(logo_as)
                ss["_autosave_sidik_gambar"] = sidik_gambar
            ss["_autosave_sidik"] = jejak
        else:
            perintah.update(simpan=True, sidik=ss.get("_autosave_sidik"))
    with slot_status_simpan:
        info_sb, muatan_sb = sb.pasang(perintah)
    if status_as == "cek" and info_sb is not None:
        ada = bool(info_sb.get("ada"))
        ss["_autosave_info"] = info_sb if ada else None
        ss["_autosave_status"] = "tanya" if ada else "aktif"
        st.rerun()
    if status_as == "memuat" and muatan_sb and muatan_sb.get("nonce") == ss.get("_sb_minta"):
        ss["_sb_terima"] = muatan_sb
        st.rerun()

if SIMPAN_BROWSER:   # browser bertanya dulu sebelum tab ditutup, supaya isian tidak hilang tak sengaja
    sb.jaga_tutup()
elif MODE_WEB:
    tp.pasang_peringatan_tutup(st)
