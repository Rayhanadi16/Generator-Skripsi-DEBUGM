import io

import docx
import pytest
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

import importer
import periksa_tulisan as pt
import rumus
from bantu_dokumen import teks_dokumen
from generator import buat_dokumen
from preview import halaman_html

M = rumus.M


def _data(isi):
    return {"identitas": {}, "bab": [{"judul": "Bab", "subbab": [{"judul": "Sub", "isi": isi}]}]}


def _dokumen(isi):
    hasil, _ = buat_dokumen(_data(isi), {}, None)
    return docx.Document(io.BytesIO(hasil if isinstance(hasil, bytes) else hasil.getvalue()))


@pytest.mark.parametrize("teks", [
    "Y = a + bX + e",
    "Z = |x| + 1",
    r"R_{it} = \frac{P_{it} − P_{i,t−1}}{P_{i,t−1}} × 100",
    r"Y_{it} = α_i + λ_t + β_1 X_{1,it} + γ_1 DER_{it} + ε_{it}",
    r"ROA = \frac{\text{Laba Bersih}}{\text{Total Aset}} × 100%",
    r"\sum_{i=1}^n (X_i − \bar{X})^2",
    r"\hat{β} = \sqrt[3]{x} + \ln x",
])
def test_teks_stabil_bolak_balik(teks):
    """Teks -> OMML -> teks harus kembali sama, supaya rumus dari draft bisa disunting lalu dibuat ulang."""
    assert rumus.ke_teks(rumus.dari_omml(rumus.ke_omml(teks))) == teks


def test_penulisan_latex_dikenali():
    assert rumus.ke_teks(rumus.urai(r"Y_{it} = \alpha + \beta_1 X_{1,it} + \varepsilon_{it}")) == \
        "Y_{it} = α + β_1 X_{1,it} + ε_{it}"
    assert rumus.ke_teks(rumus.urai(r"a <= b != c \times d")) == "a ≤ b ≠ c × d"
    assert rumus.ke_teks(rumus.dari_omml(rumus.ke_omml("a - b"))) == "a − b"         # minus Word


@pytest.mark.parametrize("teks", ["{x", "x}", "a_", r"\frac{a}", r"\sqrt", "((a)", "\x0bq", ""])
def test_teks_rusak_tidak_membuat_gagal(teks):
    rumus.ke_omml(teks)
    rumus.ke_html(teks)


def test_omml_punya_pecahan_dan_subskrip():
    om = rumus.ke_omml(r"R_{i,t} = \frac{a}{b}")
    assert om.tag == M + "oMath"
    assert om.find(f"{M}sSub/{M}sub") is not None
    assert om.find(f"{M}f/{M}num") is not None and om.find(f"{M}f/{M}den") is not None


def test_kata_panjang_tegak_huruf_tunggal_miring():
    om = rumus.ke_omml("ROA = bX")
    runs = {"".join(t.text for t in r.iter(M + "t")): r.find(f"{M}rPr/{M}sty") is not None for r in om.iter(M + "r")}
    assert runs["ROA"] is True and runs["bX"] is False


def test_word_menulis_equation_asli_dan_nomor():
    dok = _dokumen(r"[[RUMUS: Y = \frac{a}{b}]]" + "\n[[RUMUS: Z = c_{t}]]")
    rumus_par = [p for p in dok.paragraphs if p._p.find(M + "oMath") is not None]
    assert len(rumus_par) == 2
    assert rumus_par[0].text.endswith("(1)") and rumus_par[1].text.endswith("(2)")
    assert rumus_par[0]._p.find(f"{M}oMath/{M}f") is not None


def test_subskrip_di_kalimat_biasa():
    dok = _dokumen("Emisi CO_{2} naik per m^{2} lahan dan *g*_{t} tetap.")
    p = next(p for p in dok.paragraphs if "Emisi" in p.text)
    assert p.text == "Emisi CO2 naik per m2 lahan dan gt tetap."
    sub = [r.text for r in p.runs if r.font.subscript]
    sup = [r.text for r in p.runs if r.font.superscript]
    assert sub == ["2", "t"] and sup == ["2"]
    assert [r.text for r in p.runs if r.italic] == ["g"]


def test_preview_rumus_dan_subskrip():
    h = halaman_html(_data(r"Nilai CO_{2} dan m^{2}." + "\n" + r"[[RUMUS: Y = \frac{a}{b_{t}}]]"))
    assert "CO<sub>2</sub>" in h and "m<sup>2</sup>" in h
    assert 'class="fr"' in h and "<sub><i>t</i></sub>" in h


def test_periksa_tulisan_melewati_subskrip():
    kata = [k for _, _, k in pt.kata_diperiksa("Nilai Y_{sektr} dan X^{kuadrat} naik")]
    assert kata == ["Nilai", "Y", "dan", "X", "naik"]


# ---------------------------------------------------------------------------
# Impor draft
# ---------------------------------------------------------------------------
def _draft():
    dok = docx.Document()
    dok.add_paragraph("BAB I PENDAHULUAN")
    dok.add_paragraph("1.1 Latar Belakang")
    # paragraf rumus seperti buatan Word: tab, Equation, tab, nomor
    p = dok.add_paragraph()
    p.add_run("\t")
    p._p.append(rumus.ke_omml(r"R_{it} = \frac{P_{it}}{P_{i,t−1}} × 100"))
    p.add_run("\t(1)")
    # subskrip, superskrip, dan rumus kecil di tengah kalimat
    p = dok.add_paragraph("Emisi CO")
    p.add_run("2").font.subscript = True
    p.add_run(" per m")
    p.add_run("2").font.superscript = True
    p.add_run(" dengan ")
    p._p.append(rumus.ke_omml(r"β_1"))
    p.add_run(" sebagai koefisien.")
    # tautan
    p = dok.add_paragraph("Lihat ")
    link = parse_xml(f'<w:hyperlink {nsdecls("w", "r")} r:id="rId99"><w:r><w:t>situs BPS</w:t></w:r></w:hyperlink>')
    p._p.append(link)
    p.add_run(" ya.")
    # tabel dengan miring dan subskrip
    t = dok.add_table(rows=1, cols=2)
    sel = t.cell(0, 0).paragraphs[0]
    sel.add_run("error").italic = True
    sel.add_run(" term")
    sel = t.cell(0, 1).paragraphs[0]
    sel.add_run("β")
    sel.add_run("1").font.subscript = True
    t.cell(0, 1).add_paragraph("baris dua | x")
    buf = io.BytesIO()
    dok.save(buf)
    return buf.getvalue()


def test_impor_membaca_rumus_subskrip_tautan_dan_tabel():
    blok, _ = importer.ekstrak_blok(_draft())
    rumus_blok = [b for b in blok if b["jenis"] == "rumus"]
    assert [b["markup"] for b in rumus_blok] == [r"[[RUMUS: R_{it} = \frac{P_{it}}{P_{i,t−1}} × 100]]"]
    assert not any(b["jenis"] == "paragraf" and b["teks"].strip() == "(1)" for b in blok)
    markup = [b.get("markup") for b in blok if b["jenis"] == "paragraf"]
    assert "Emisi CO_{2} per m^{2} dengan *β*_{1} sebagai koefisien." in markup
    assert "Lihat situs BPS ya." in markup
    tabel = next(b for b in blok if b["jenis"] == "tabel")
    assert tabel["baris"] == [["*error* term", "β_{1} baris dua / x"]]


def test_impor_rumus_masuk_subbab_dan_jadi_equation():
    hasil = importer.lacak_draft(_draft())
    b = next(b for b in hasil["blok"] if b["jenis"] == "rumus")
    assert b["tujuan"].startswith("bab|")
    data, _ = importer.susun_data(hasil)
    data["identitas"] = {}
    isi = data["bab"][0]["subbab"][0]["isi"]
    assert r"[[RUMUS: R_{it} = \frac{P_{it}}{P_{i,t−1}} × 100]]" in isi
    hasil_docx, _ = buat_dokumen(data, {}, None)
    teks = teks_dokumen(hasil_docx if isinstance(hasil_docx, bytes) else hasil_docx.getvalue())
    assert "\tR_{it} = \\frac{P_{it}}{P_{i,t−1}} × 100\t(1)" in teks
