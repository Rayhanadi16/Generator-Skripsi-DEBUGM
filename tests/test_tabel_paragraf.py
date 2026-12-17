"""Lebar kolom tabel otomatis, ukuran huruf tabel, dan jarak antarparagraf."""
import io

import docx
from docx.oxml.ns import qn
from docx.shared import Pt

import generator
import preview
from generator import FORMAT_DEB_SV_UGM, format_dari, lebar_kolom_tabel

TABEL_LEBAR = [
    ["Penulis (tahun)", "Wilayah dan data", "Metode", "Variabel utama", "Temuan utama", "Catatan"],
    ["Penulis A (2020)", "Provinsi contoh; 2010–2020", "Regresi panel", "Pertumbuhan pengolahan",
     "Pengaruh positif signifikan", "Data provinsi"],
    ["Penulis B (2021)", "Kabupaten contoh", "Efek tetap", "Pertumbuhan pengolahan",
     "Pertumbuhan berpengaruh", "Kataterpanjangsekalidisini"],
    ["Penulis C (2022)", "Kota contoh", "Regresi panel", "Pertumbuhan perdagangan",
     "Pertumbuhan berpengaruh", "Data kota"],
]


def _data(isi, fmt=None):
    data = {"identitas": {}, "pengesahan": {}, "bab": [{"judul": "Uji", "subbab": [{"judul": "Isi", "isi": isi}]}]}
    if fmt is not None:
        data["format"] = fmt
    return data


def _dokumen(data):
    hasil = generator.buat_dokumen(data, {}, None)
    return docx.Document(io.BytesIO(hasil[0] if isinstance(hasil, tuple) else hasil))


def _isi_tabel(sel):
    return "[[TABEL: Contoh]]\n" + "\n".join(" | ".join(r) for r in sel) + "\n[[/TABEL]]"


def test_lebar_kolom_selalu_pas_bidang_teks():
    for sel in (TABEL_LEBAR, [["No", "Nama"], ["1", "Budi"]], [["Satu kolom saja"]]):
        for ukuran in (9, 10, 12):
            lebar = lebar_kolom_tabel(sel, 14.0, ukuran)
            assert len(lebar) == max(len(r) for r in sel)
            assert abs(sum(lebar) - 14.0) < 0.05
            assert min(lebar) > 0


def test_kolom_isi_panjang_lebih_lebar():
    sel = [["No", "Keterangan"], ["1", "Kalimat keterangan yang cukup panjang untuk satu sel tabel ini"]]
    no, ket = lebar_kolom_tabel(sel, 14.0)
    assert ket > 3 * no


def test_kata_jarang_dikorbankan_lebih_dulu():
    """Kata panjang yang muncul sekali boleh dipenggal; kata yang sering muncul jangan."""
    lebar = lebar_kolom_tabel(TABEL_LEBAR, 14.0, 10)
    cm_em = 10 * 2.54 / 72
    perlu = generator._lebar_em("Pertumbuhan") * cm_em + 0.4
    assert lebar[3] >= perlu and lebar[4] >= perlu
    assert lebar[5] < generator._lebar_em("Kataterpanjangsekalidisini") * cm_em + 0.4


def test_tabel_word_berlebar_tetap_dan_tidak_lewat_margin():
    dok = _dokumen(_data(_isi_tabel(TABEL_LEBAR)))
    t = dok.tables[-1]
    tblpr = t._tbl.tblPr
    assert tblpr.find(qn("w:tblLayout")).get(qn("w:type")) == "fixed"
    tblw = tblpr.find(qn("w:tblW"))
    assert tblw.get(qn("w:type")) == "dxa"
    lebar_teks = 21.0 - 4.0 - 3.0
    assert abs(int(tblw.get(qn("w:w"))) / 567 - lebar_teks) < 0.05
    lebar_sel = [c.width.cm for c in t.rows[1].cells]
    assert abs(sum(lebar_sel) - lebar_teks) < 0.05
    assert len(set(round(x, 1) for x in lebar_sel)) > 1      # tidak lagi dibagi rata


def test_ukuran_huruf_tabel_ikut_pengaturan():
    assert _dokumen(_data(_isi_tabel(TABEL_LEBAR))).styles["Isi Tabel"].font.size == Pt(12)
    dok = _dokumen(_data(_isi_tabel(TABEL_LEBAR), {"huruf_tabel_pt": 10}))
    assert dok.styles["Isi Tabel"].font.size == Pt(10)
    assert dok.styles["Normal"].font.size == Pt(12)          # naskah tetap 12


def test_jarak_antarparagraf_bawaan_nol_dan_bisa_diatur():
    isi = "Paragraf pertama.\nParagraf kedua."
    for fmt, harap in ((None, None), ({"jarak_paragraf_pt": 6}, Pt(6))):
        dok = _dokumen(_data(isi, fmt))
        p = [x for x in dok.paragraphs if x.text.startswith("Paragraf ")]
        assert len(p) == 2
        assert all(x.paragraph_format.space_after == harap for x in p)
    assert dok.styles["Normal"].paragraph_format.space_after == Pt(0)


def test_format_dari_membatasi_dan_menerima_file_lama():
    assert format_dari({})["jarak_paragraf_pt"] == 0 and format_dari({})["huruf_tabel_pt"] == 12
    fmt = format_dari({"format": {"jarak_paragraf_pt": "40", "huruf_tabel_pt": 4}})
    assert fmt["jarak_paragraf_pt"] == 12 and fmt["huruf_tabel_pt"] == 9
    fmt = format_dari({"format": {"margin_atas_cm": 3, "huruf_tabel_pt": "10,5"}})
    assert fmt["margin_atas_cm"] == 3 and fmt["huruf_tabel_pt"] == 10.5
    # fmt buatan sendiri tanpa kunci baru tetap jalan
    lama = {k: v for k, v in FORMAT_DEB_SV_UGM.items() if k not in generator.ATURAN_TAMBAHAN}
    generator.buat_dokumen(_data(_isi_tabel(TABEL_LEBAR)), {}, None, fmt=lama)
    preview.halaman_html(_data(_isi_tabel(TABEL_LEBAR)), {}, None, fmt=lama)


def test_preview_tabel_dan_rumus_tidak_meluber():
    isi = _isi_tabel(TABEL_LEBAR) + "\n[[RUMUS: y = \\frac{a - b}{c}]]"
    h = preview.halaman_html(_data(isi, {"jarak_paragraf_pt": 6, "huruf_tabel_pt": 10}), {}, None)
    assert "<colgroup>" in h and "table-layout:fixed" in h and "overflow-wrap:anywhere" in h
    assert "font-size:10pt" in h and ".p { margin-bottom:6pt; }" in h.replace("6.0pt", "6pt")
    assert ".fr > span { white-space:nowrap;" in h


def test_pengaturan_di_tab_format(aplikasi):
    from conftest import ke_tahap
    at = ke_tahap(aplikasi, "periksa")
    assert not at.exception
    huruf = next(x for x in at.number_input if x.label == "Ukuran huruf tabel (pt)")
    jarak = next(x for x in at.number_input if x.label == "Jarak antarparagraf (pt)")
    assert huruf.value == 12 and jarak.value == 0
    assert not any(b.label == "Kembalikan ke bawaan panduan" for b in at.button)
    huruf.set_value(10.0).run()
    assert not at.exception
    tombol = next(b for b in at.button if b.label == "Kembalikan ke bawaan panduan")
    tombol.click().run()
    assert at.session_state["mg_huruf_tabel_pt"] == 12


URUTAN_SKEMA = {   # urutan anak elemen menurut skema Word; salah urut membuat Word menganggap file rusak
    "tblPr": "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc "
             "tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription",
    "trPr": "cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc hidden",
    "tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark",
    "sectPr": "headerReference footerReference footnotePr endnotePr type pgSz pgMar paperSrc pgBorders lnNumType "
              "pgNumType cols formProt vAlign noEndnote titlePg textDirection bidi rtlGutter docGrid printerSettings",
}


def test_urutan_elemen_sesuai_skema_word():
    import json
    from pathlib import Path
    data = json.loads((Path(__file__).parent.parent / "contoh_data.json").read_text())
    data["bab"][0]["subbab"][0]["isi"] += "\n" + _isi_tabel(TABEL_LEBAR)
    dok = _dokumen(data)
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    for induk, urutan in URUTAN_SKEMA.items():
        urutan = urutan.split()
        for el in dok.element.body.iter(w + induk):
            anak = [c.tag.replace(w, "") for c in el if c.tag.startswith(w)]
            assert all(a in urutan for a in anak), (induk, anak)
            assert [urutan.index(a) for a in anak] == sorted(urutan.index(a) for a in anak), (induk, anak)


def test_word_tidak_memperbarui_daftar_saat_dibuka():
    """updateFields membuat Word mengisi daftar sebelum halaman dihitung, jadi semua nomornya 1."""
    import json
    from pathlib import Path
    from generator import PETUNJUK_DAFTAR
    data = json.loads((Path(__file__).parent.parent / "contoh_data.json").read_text())
    dok = _dokumen(data)
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    assert dok.settings.element.find(w + "updateFields") is None
    assert not [el for el in dok.element.body.iter(w + "fldChar") if el.get(w + "dirty")]
    assert any(PETUNJUK_DAFTAR in p.text for p in dok.paragraphs)


def test_field_daftar_tabel_tanpa_pemisah_wilayah():
    """\\t "Judul Tabel,1" kosong di Word berwilayah Indonesia (pemisahnya titik koma)."""
    import json
    import re
    from pathlib import Path
    data = json.loads((Path(__file__).parent.parent / "contoh_data.json").read_text())
    data["bab"][0]["subbab"][0]["isi"] += "\n" + _isi_tabel(TABEL_LEBAR)
    dok = _dokumen(data)
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    kode = [t.text for t in dok.element.body.iter(w + "instrText") if "TOC" in (t.text or "")]
    daftar = [k for k in kode if "\\t" in k]
    assert any('"Judul Tabel"' in k for k in daftar)
    assert not any(re.search(r'\\t "[^"]*[,;]', k) for k in daftar), daftar
    gaya = {p.style.name for p in dok.paragraphs if p.text.startswith("Tabel ")}
    assert "Judul Tabel" in gaya


def test_sampul_judul_panjang_tetap_satu_halaman():
    """Jarak sampul dirapatkan bila judul panjang, dan generator serta preview memakai angka yang sama."""
    from generator import FORMAT_DEB_SV_UGM, JARAK_SAMPUL, jarak_sampul
    pendek = {"judul_id": "Analisis Data", "judul_en": "Data Analysis"}
    panjang = {"judul_id": " ".join(["Pengaruh Variabel Ekonomi Makro terhadap Kinerja Sektor"] * 4),
               "judul_en": " ".join(["The Effect of Macroeconomic Variables on Sector Performance"] * 4)}
    longgar = jarak_sampul(pendek, FORMAT_DEB_SV_UGM)
    rapat = jarak_sampul(panjang, FORMAT_DEB_SV_UGM)
    assert all(rapat[k] < longgar[k] <= JARAK_SAMPUL[k] for k in JARAK_SAMPUL)
    assert all(v >= 0 for v in rapat.values())

    import json
    from pathlib import Path
    data = json.loads((Path(__file__).parent.parent / "contoh_data.json").read_text())
    data["identitas"].update(panjang)
    dok = _dokumen(data)
    assert dok.paragraphs[2].paragraph_format.space_after.pt == rapat["judul_en"]

    import preview
    html = preview.halaman_html(data, {}, None)
    assert f"margin-bottom:{rapat['judul_en']}pt" in html and f"margin-bottom:{rapat['nim']}pt" in html
