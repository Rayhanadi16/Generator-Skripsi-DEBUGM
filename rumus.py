"""
Rumus: penulisan ringkas mirip LaTeX <-> Equation Word (OMML) <-> HTML preview.

Penulisan di dalam [[RUMUS: ...]]:
    X_{it}  X^{2}  X_i          subskrip dan superskrip (berlaku untuk kata atau kurung tepat di depannya)
    \\frac{a}{b}  \\sqrt{x}       pecahan dan akar (\\sqrt[3]{x} untuk akar pangkat tiga)
    \\sum_{i=1}^{n} X_i          sigma, juga \\prod dan \\int
    \\beta  \\alpha  \\epsilon     huruf Yunani, atau langsung ketik β, α, ε
    \\bar{X}  \\hat{\\beta}        garis dan topi di atas huruf
    \\text{Laba Bersih}          teks biasa (tegak, spasi dipertahankan)
    <=  >=  !=  \\times  \\pm     tanda
    \\ln  \\log  \\max            nama fungsi, ditulis tegak

Semua bentuk lewat satu pohon (daftar simpul):
    ("t", teks, tegak)           potongan teks; tegak=True untuk nama fungsi, tanda, dan \\text
    ("sub", dasar, bawah)  ("sup", dasar, atas)  ("subsup", dasar, bawah, atas)
    ("frac", pembilang, penyebut)  ("sqrt", isi, derajat|None)
    ("d", buka, tutup, isi)  ("nary", simbol, bawah, atas, isi)  ("acc", tanda, isi)
dasar/bawah/atas/isi adalah daftar simpul. Pengurai tidak pernah gagal: kurung yang tidak tertutup
dianggap berakhir di ujung teks, dan tanda yang tidak dikenal ditulis apa adanya.

Fungsi:
    urai(teks)              -> pohon
    ke_omml(teks)           -> elemen m:oMath untuk ditempel di paragraf Word
    ke_html(teks)           -> HTML untuk preview
    dari_omml(el)           -> pohon dari m:oMath (draft Word)
    ke_teks(pohon)          -> penulisan ringkas untuk [[RUMUS: ...]]
    ke_teks_sebaris(pohon)  -> versi untuk kalimat biasa: hanya _{...} dan ^{...}
"""

import html
import re

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"

YUNANI = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
    "eta": "η", "theta": "θ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ",
    "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ",
    "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}
TANDA = {
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥",
    "ne": "≠", "neq": "≠", "approx": "≈", "equiv": "≡", "sim": "~", "infty": "∞", "partial": "∂",
    "nabla": "∇", "to": "→", "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒", "in": "∈",
    "notin": "∉", "forall": "∀", "exists": "∃", "cap": "∩", "cup": "∪", "subset": "⊂", "ldots": "…",
    "cdots": "⋯", "prime": "′", "percent": "%",
}
NARY = {"sum": "∑", "prod": "∏", "int": "∫", "iint": "∬", "oint": "∮"}
AKSEN = {"bar": "̅", "overline": "̅", "hat": "̂", "widehat": "̂", "tilde": "̃",
         "dot": "̇", "ddot": "̈", "vec": "⃗"}
GABUNG = {"<=": "≤", ">=": "≥", "!=": "≠", "+-": "±", "->": "→"}
OPERATOR = set("=+−-±×÷≤≥≠≈<>→⇒∈≡")
KURUNG = {"(": ")", "[": "]"}
FUNGSI = {"ln", "lg", "lim", "log", "exp", "sin", "cos", "tan", "max", "min", "det", "var", "cov", "arg"}
KONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


# ---------------------------------------------------------------------------
# Teks -> pohon
# ---------------------------------------------------------------------------
class _Pengurai:
    def __init__(self, teks):
        self.s = teks or ""
        self.i = 0

    def lihat(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def daftar(self, tutup=None):
        hasil = []
        while self.i < len(self.s):
            c = self.lihat()
            if tutup and c == tutup:
                self.i += 1
                return hasil
            if c == "}" and tutup is None:      # kurung kurawal lebih: tulis apa adanya
                self.i += 1
                hasil.append(("t", "}", False))
                continue
            if c in " \t":
                self.i += 1
                hasil.append(("spasi",))
                continue
            simpul = self.atom(tutup)
            if simpul is None:
                continue
            hasil.append(self.skrip(simpul))
        return hasil

    def skrip(self, simpul):
        """Pasang _ dan ^ yang langsung menyusul simpul."""
        bawah = atas = None
        while self.lihat() in ("_", "^") and self.i + 1 < len(self.s):
            jenis = self.lihat()
            self.i += 1
            arg = self.argumen()
            if jenis == "_":
                bawah = arg
            else:
                atas = arg
        if simpul[0] == "nary":
            _, sim, b, a, isi = simpul
            simpul = ("nary", sim, bawah if bawah is not None else b, atas if atas is not None else a, isi)
            if not simpul[4]:
                simpul = ("nary", simpul[1], simpul[2], simpul[3], self.badan())
            return simpul
        if bawah is not None and atas is not None:
            return ("subsup", [simpul], bawah, atas)
        if bawah is not None:
            return ("sub", [simpul], bawah)
        if atas is not None:
            return ("sup", [simpul], atas)
        return simpul

    def badan(self):
        while self.lihat() in (" ", "\t"):
            self.i += 1
        if not self.lihat() or self.lihat() in "})]" or self.lihat() in OPERATOR:
            return []
        simpul = self.atom(None)
        return [self.skrip(simpul)] if simpul is not None else []

    def argumen(self):
        """Argumen satu simpul: {grup}, satu perintah, atau satu karakter."""
        while self.lihat() in (" ", "\t"):
            self.i += 1
        c = self.lihat()
        if c == "{":
            self.i += 1
            return self.daftar("}")
        if c == "\\":
            simpul = self.perintah()
            return [simpul] if simpul is not None else []
        if not c:
            return []
        self.i += 1
        return [("t", c, False)]

    def atom(self, tutup):
        s, c = self.s, self.lihat()
        if c == "{":
            self.i += 1
            return ("grup", self.daftar("}"))
        if c in KURUNG and self._ada_penutup(KURUNG[c]):
            self.i += 1
            return ("d", c, KURUNG[c], self.daftar(KURUNG[c]))
        if c == "\\":
            return self.perintah()
        dua = s[self.i:self.i + 2]
        if dua in GABUNG:
            self.i += 2
            return ("t", GABUNG[dua], False)
        m = re.compile(r"[^\W\d_]+").match(s, self.i)
        if m:
            self.i = m.end()
            return ("t", m.group(0), False)
        m = re.compile(r"\d+(?:[.,]\d+)*").match(s, self.i)
        if m:
            self.i = m.end()
            return ("t", m.group(0), False)
        self.i += 1
        return ("t", c, False)

    def _ada_penutup(self, penutup):
        buka, kedalaman = self.lihat(), 0
        for c in self.s[self.i:]:
            if c == buka:
                kedalaman += 1
            elif c == penutup:
                kedalaman -= 1
                if kedalaman == 0:
                    return True
        return False

    def perintah(self):
        self.i += 1                                  # lewati "\"
        m = re.compile(r"[A-Za-z]+").match(self.s, self.i)
        if not m:                                    # \{ \} \_ \^ \\ \% -> karakter itu sendiri
            c = self.lihat()
            self.i += 1 if c else 0
            return ("t", c, False) if c and c != "\\" else None
        nama = m.group(0)
        self.i = m.end()
        if nama == "frac":
            return ("frac", self.argumen(), self.argumen())
        if nama == "sqrt":
            derajat = None
            if self.lihat() == "[":
                self.i += 1
                derajat = self.daftar("]")
            return ("sqrt", self.argumen(), derajat)
        if nama in ("text", "mathrm", "textrm"):
            if self.lihat() != "{":
                return ("t", nama, True)
            akhir = self.s.find("}", self.i)
            akhir = len(self.s) if akhir < 0 else akhir
            isi = self.s[self.i + 1:akhir]
            self.i = akhir + 1
            return ("t", isi, True)
        if nama in AKSEN:
            return ("acc", AKSEN[nama], self.argumen())
        if nama in NARY:
            return ("nary", NARY[nama], None, None, [])
        if nama in YUNANI:
            return ("t", YUNANI[nama], False)
        if nama in TANDA:
            return ("t", TANDA[nama], True)
        if nama in ("left", "right", "quad", "qquad"):
            return None
        return ("t", nama, True)                     # \ln, \log, \max: nama fungsi


def _kata(simpul):
    """Kata tiga huruf atau lebih (ROA, Laba) ditulis tegak, seperti nama variabel di laporan keuangan."""
    return simpul[0] == "t" and (simpul[2] or (len(simpul[1]) >= 3 and simpul[1].isalpha()))


def _rapikan(daftar):
    """Spasi hanya dipertahankan di antara dua kata (Laba Bersih); di tempat lain Word yang mengatur jarak."""
    hasil = []
    for k, s in enumerate(daftar):
        if s[0] == "spasi":
            kiri = next((x for x in reversed(daftar[:k]) if x[0] != "spasi"), None)
            kanan = next((x for x in daftar[k + 1:] if x[0] != "spasi"), None)
            if kiri and kanan and _kata(kiri) and _kata(kanan) and hasil and hasil[-1][0] != "spasi":
                hasil.append(("spasi",))
            continue
        if s[0] == "grup":
            hasil.extend(_rapikan(s[1]))
            continue
        hasil.append(_rapikan_simpul(s))
    return hasil


def _rapikan_simpul(s):
    j = s[0]
    if j in ("sub", "sup"):
        return (j, _rapikan(s[1]), _rapikan(s[2]))
    if j == "subsup":
        return (j, _rapikan(s[1]), _rapikan(s[2]), _rapikan(s[3]))
    if j == "frac":
        return (j, _rapikan(s[1]), _rapikan(s[2]))
    if j == "sqrt":
        return (j, _rapikan(s[1]), _rapikan(s[2]) if s[2] is not None else None)
    if j == "d":
        return (j, s[1], s[2], _rapikan(s[3]))
    if j == "nary":
        return (j, s[1], _rapikan(s[2] or []), _rapikan(s[3] or []), _rapikan(s[4]))
    if j == "acc":
        return (j, s[1], _rapikan(s[2]))
    return s


def urai(teks):
    return _rapikan(_Pengurai(teks).daftar())


# ---------------------------------------------------------------------------
# Pohon -> OMML
# ---------------------------------------------------------------------------
def _el(tag, *anak, **attr):
    e = OxmlElement(tag)
    for k, v in attr.items():
        e.set(qn(k.replace("_", ":", 1)), v)
    for a in anak:
        e.append(a)
    return e


def _wadah(tag, daftar):
    e = _el(tag)
    for x in _omml_daftar(daftar):
        e.append(x)
    return e


def _run(teks, tegak=False, normal=False):
    r = _el("m:r")
    if normal:
        r.append(_el("m:rPr", _el("m:nor")))
    elif tegak:
        r.append(_el("m:rPr", _el("m:sty", m_val="p")))
    t = _el("m:t")
    t.text = KONTROL.sub("", teks).replace("-", "−")
    if teks != teks.strip():
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    return r


def _omml_daftar(daftar):
    hasil = []
    for s in daftar:
        j = s[0]
        if j == "spasi":
            hasil.append(_run(" ", normal=True))
        elif j == "t":
            hasil.append(_run(s[1], tegak=_kata(s), normal=s[2] and " " in s[1]))
        elif j == "sub":
            hasil.append(_el("m:sSub", _wadah("m:e", s[1]), _wadah("m:sub", s[2])))
        elif j == "sup":
            hasil.append(_el("m:sSup", _wadah("m:e", s[1]), _wadah("m:sup", s[2])))
        elif j == "subsup":
            hasil.append(_el("m:sSubSup", _wadah("m:e", s[1]), _wadah("m:sub", s[2]), _wadah("m:sup", s[3])))
        elif j == "frac":
            hasil.append(_el("m:f", _wadah("m:num", s[1]), _wadah("m:den", s[2])))
        elif j == "sqrt":
            pr = _el("m:radPr") if s[2] else _el("m:radPr", _el("m:degHide", m_val="1"))
            hasil.append(_el("m:rad", pr, _wadah("m:deg", s[2] or []), _wadah("m:e", s[1])))
        elif j == "d":
            pr = _el("m:dPr")
            if s[1] != "(":
                pr.append(_el("m:begChr", m_val=s[1]))
                pr.append(_el("m:endChr", m_val=s[2]))
            hasil.append(_el("m:d", pr, _wadah("m:e", s[3])))
        elif j == "nary":
            pr = _el("m:naryPr", _el("m:chr", m_val=s[1]),
                     _el("m:limLoc", m_val="subSup" if s[1] in "∫∬∮" else "undOvr"))
            if not s[2]:
                pr.append(_el("m:subHide", m_val="1"))
            if not s[3]:
                pr.append(_el("m:supHide", m_val="1"))
            hasil.append(_el("m:nary", pr, _wadah("m:sub", s[2] or []), _wadah("m:sup", s[3] or []),
                             _wadah("m:e", s[4])))
        elif j == "acc":
            hasil.append(_el("m:acc", _el("m:accPr", _el("m:chr", m_val=s[1])), _wadah("m:e", s[2])))
    return hasil


def ke_omml(teks):
    return _wadah("m:oMath", urai(teks))


# ---------------------------------------------------------------------------
# Pohon -> HTML (preview)
# ---------------------------------------------------------------------------
def _html_daftar(daftar):
    out = []
    for s in daftar:
        j = s[0]
        if j == "spasi":
            out.append(" ")
        elif j == "t":
            teks = html.escape(s[1].replace("-", "−"))
            if s[1] in OPERATOR or s[1] == "-":
                out.append(f" {teks} ")
            elif not _kata(s) and any(c.isalpha() for c in s[1]):
                out.append(f"<i>{teks}</i>")
            else:
                out.append(teks)
        elif j == "sub":
            out.append(f"{_html_daftar(s[1])}<sub>{_html_daftar(s[2])}</sub>")
        elif j == "sup":
            out.append(f"{_html_daftar(s[1])}<sup>{_html_daftar(s[2])}</sup>")
        elif j == "subsup":
            out.append(f'{_html_daftar(s[1])}<span class="ss"><span>{_html_daftar(s[3])}</span>'
                       f'<span>{_html_daftar(s[2])}</span></span>')
        elif j == "frac":
            out.append(f'<span class="fr"><span>{_html_daftar(s[1])}</span><span>{_html_daftar(s[2])}</span></span>')
        elif j == "sqrt":
            derajat = f"<sup>{_html_daftar(s[2])}</sup>" if s[2] else ""
            out.append(f'{derajat}√<span class="akar">{_html_daftar(s[1])}</span>')
        elif j == "d":
            out.append(f"{html.escape(s[1])}{_html_daftar(s[3])}{html.escape(s[2])}")
        elif j == "nary":
            out.append(f'<span class="nr"><span>{_html_daftar(s[3] or [])}</span><span class="sb">{s[1]}</span>'
                       f'<span>{_html_daftar(s[2] or [])}</span></span>{_html_daftar(s[4])}')
        elif j == "acc":
            out.append(f"{_html_daftar(s[2])}{s[1]}")
    return "".join(out)


def ke_html(teks):
    return re.sub(r" {2,}", " ", _html_daftar(urai(teks))).strip()


# ---------------------------------------------------------------------------
# OMML (draft Word) -> pohon
# ---------------------------------------------------------------------------
def _anak(el, nama):
    return el.find(M + nama)


def _isi(el):
    return dari_omml(el) if el is not None else []


def _val(el, nama, bawaan):
    x = el.find(f"{M}{nama}") if el is not None else None
    return x.get(M + "val", bawaan) if x is not None else bawaan


def dari_omml(el):
    """Pohon dari m:oMath (atau bagian di dalamnya). Bagian yang tidak dikenal diambil teksnya saja."""
    hasil = []
    for x in el:
        if not isinstance(x.tag, str) or not x.tag.startswith(M):
            continue
        j = x.tag[len(M):]
        if j == "r":
            teks = "".join(t.text or "" for t in x.iter(M + "t"))
            rpr = _anak(x, "rPr")
            tegak = rpr is not None and (_val(rpr, "sty", "") == "p" or _anak(rpr, "nor") is not None)
            if teks:
                hasil.append(("t", teks, tegak))
        elif j == "sSub":
            hasil.append(("sub", _isi(_anak(x, "e")), _isi(_anak(x, "sub"))))
        elif j == "sSup":
            hasil.append(("sup", _isi(_anak(x, "e")), _isi(_anak(x, "sup"))))
        elif j == "sSubSup":
            hasil.append(("subsup", _isi(_anak(x, "e")), _isi(_anak(x, "sub")), _isi(_anak(x, "sup"))))
        elif j == "f":
            if _val(_anak(x, "fPr"), "type", "bar") == "lin":
                hasil += _isi(_anak(x, "num")) + [("t", "/", False)] + _isi(_anak(x, "den"))
            else:
                hasil.append(("frac", _isi(_anak(x, "num")), _isi(_anak(x, "den"))))
        elif j == "rad":
            sembunyi = _val(_anak(x, "radPr"), "degHide", "0") in ("1", "on", "true")
            derajat = None if sembunyi else (_isi(_anak(x, "deg")) or None)
            hasil.append(("sqrt", _isi(_anak(x, "e")), derajat))
        elif j == "d":
            pr = _anak(x, "dPr")
            buka, tutup, pisah = _val(pr, "begChr", "("), _val(pr, "endChr", ")"), _val(pr, "sepChr", "|")
            isi = []
            for k, e in enumerate(x.findall(M + "e")):
                if k:
                    isi.append(("t", pisah, False))
                isi += _isi(e)
            hasil.append(("d", buka, tutup, isi))
        elif j == "nary":
            pr = _anak(x, "naryPr")
            hasil.append(("nary", _val(pr, "chr", "∫"), _isi(_anak(x, "sub")), _isi(_anak(x, "sup")),
                          _isi(_anak(x, "e"))))
        elif j == "acc":
            hasil.append(("acc", _val(_anak(x, "accPr"), "chr", "̂"), _isi(_anak(x, "e"))))
        elif j == "bar":
            hasil.append(("acc", "̅", _isi(_anak(x, "e"))))
        elif j == "func":
            nama = _isi(_anak(x, "fName"))
            hasil += [("t", s[1], True) if s[0] == "t" else s for s in nama] + [("spasi",)] + _isi(_anak(x, "e"))
        elif j in ("limLow", "limUpp"):
            hasil.append(("sub" if j == "limLow" else "sup", _isi(_anak(x, "e")), _isi(_anak(x, "lim"))))
        elif j in ("eqArr", "m"):
            baris = x.findall(M + "e") if j == "eqArr" else x.findall(M + "mr")
            for k, e in enumerate(baris):
                if k:
                    hasil.append(("t", ";", False))
                hasil += _isi(e)
        elif j in ("rPr", "ctrlPr") or j.endswith("Pr"):
            continue
        else:                                        # oMath, oMathPara, box, borderBox, groupChr, e, ...
            hasil += dari_omml(x)
    return _satukan(hasil)


def _satukan(daftar):
    """Word sering menyimpan satu huruf per run (R, O, A); gabungkan jadi satu kata (ROA)."""
    hasil = []
    for s in daftar:
        if (s[0] == "t" and hasil and hasil[-1][0] == "t" and hasil[-1][2] == s[2]
                and hasil[-1][1].isalnum() and s[1].isalnum()):
            hasil[-1] = ("t", hasil[-1][1] + s[1], s[2])
        else:
            hasil.append(s)
    return hasil


# ---------------------------------------------------------------------------
# Pohon -> teks
# ---------------------------------------------------------------------------
_NAMA_NARY = {v: k for k, v in NARY.items()}
_NAMA_AKSEN = {"̅": "bar", "̄": "bar", "¯": "bar", "̂": "hat", "^": "hat",
               "̃": "tilde", "~": "tilde", "̇": "dot", "̈": "ddot", "⃗": "vec"}


def _lolos(teks):
    return re.sub(r"([{}_^\\])", r"\\\1", teks)


def _satu_atom(daftar):
    if len(daftar) != 1:
        return False
    s = daftar[0]
    return s[0] in ("d", "frac", "sqrt", "acc") or (s[0] == "t" and (len(s[1]) == 1 or s[1].isalnum()))


def _teks_daftar(daftar, dalam_skrip=False):
    out = []
    for s in daftar:
        j = s[0]
        if j == "spasi":
            out.append(" ")
        elif j == "t":
            teks = s[1]
            if s[2] and " " in teks.strip():
                out.append(f"\\text{{{teks}}}")
            elif s[2] and teks.isalpha() and len(teks) < 3:
                out.append(f"\\{teks} " if teks in FUNGSI else f"\\text{{{teks}}}")
            elif teks in OPERATOR and not dalam_skrip:
                out.append(f" {teks} ")
            else:
                out.append(_lolos(teks.strip() or teks))
        elif j in ("sub", "sup", "subsup"):
            dasar = _teks_daftar(s[1], dalam_skrip)
            out.append(dasar if _satu_atom(s[1]) or not dasar else "{" + dasar + "}")
            if j in ("sub", "subsup"):
                out.append(_skrip("_", s[2]))
            if j in ("sup", "subsup"):
                out.append(_skrip("^", s[3] if j == "subsup" else s[2]))
        elif j == "frac":
            out.append(f"\\frac{{{_teks_daftar(s[1])}}}{{{_teks_daftar(s[2])}}}")
        elif j == "sqrt":
            derajat = f"[{_teks_daftar(s[2])}]" if s[2] else ""
            out.append(f"\\sqrt{derajat}{{{_teks_daftar(s[1])}}}")
        elif j == "d":
            out.append(f"{s[1]}{_teks_daftar(s[3], dalam_skrip)}{s[2]}")
        elif j == "nary":
            nama = _NAMA_NARY.get(s[1])
            out.append(f"\\{nama}" if nama else s[1])
            if s[2]:
                out.append(_skrip("_", s[2]))
            if s[3]:
                out.append(_skrip("^", s[3]))
            out.append(" " + _teks_daftar(s[4], dalam_skrip))
        elif j == "acc":
            nama = _NAMA_AKSEN.get(s[1])
            isi = _teks_daftar(s[2], dalam_skrip)
            out.append(f"\\{nama}{{{isi}}}" if nama else isi + s[1])
    return "".join(out)


def _skrip(tanda, daftar):
    isi = _teks_daftar(daftar, dalam_skrip=True).strip()
    return f"{tanda}{isi}" if len(isi) == 1 and isi.isalnum() else f"{tanda}{{{isi}}}"


def ke_teks(daftar):
    teks = _teks_daftar(daftar)
    teks = re.sub(r"(?<!\\)([_^][^\W_])(?=[^\W_])", r"\1 ", teks)     # β_1 X, bukan β_1X
    return re.sub(r" {2,}", " ", teks).strip()


def ke_teks_sebaris(daftar, dalam_skrip=False, miring=False):
    """Untuk rumus kecil di tengah kalimat: pecahan jadi a/b, akar jadi √(x), hanya _{...} dan ^{...} yang tersisa.
    miring=True menandai huruf variabel dengan *...* seperti tampilannya di Equation Word."""
    out = []
    for s in daftar:
        j = s[0]
        if j == "spasi":
            out.append(" ")
        elif j == "t":
            if s[1] in OPERATOR and not dalam_skrip:
                out.append(f" {s[1]} ")
            elif miring and not dalam_skrip and not _kata(s) and s[1].isalpha():
                out.append(f"*{s[1]}*")
            else:
                out.append(s[1])
        elif j in ("sub", "sup", "subsup"):
            out.append(ke_teks_sebaris(s[1], dalam_skrip, miring))
            if j in ("sub", "subsup"):
                out.append("_{" + _datar(s[2]) + "}")
            if j in ("sup", "subsup"):
                out.append("^{" + _datar(s[3] if j == "subsup" else s[2]) + "}")
        elif j == "frac":
            pembilang, penyebut = ke_teks_sebaris(s[1], dalam_skrip, miring), ke_teks_sebaris(s[2], dalam_skrip, miring)
            bungkus = lambda t: t if re.fullmatch(r"[\w.,_{}^*]+", t) else f"({t})"   # noqa: E731
            out.append(f"{bungkus(pembilang)}/{bungkus(penyebut)}")
        elif j == "sqrt":
            out.append(f"√({ke_teks_sebaris(s[1], dalam_skrip, miring)})")
        elif j == "d":
            out.append(f"{s[1]}{ke_teks_sebaris(s[3], dalam_skrip, miring)}{s[2]}")
        elif j == "nary":
            out.append(s[1])
            if s[2]:
                out.append("_{" + _datar(s[2]) + "}")
            if s[3]:
                out.append("^{" + _datar(s[3]) + "}")
            out.append(" " + ke_teks_sebaris(s[4], dalam_skrip, miring))
        elif j == "acc":
            out.append(ke_teks_sebaris(s[2], dalam_skrip, miring) + s[1])
    return re.sub(r" {2,}", " ", "".join(out)).strip()


def _datar(daftar):
    """Isi subskrip di kalimat biasa tidak boleh punya kurung kurawal bersarang."""
    return re.sub(r"[_^]\{([^{}]*)\}", r"\1", ke_teks_sebaris(daftar, True)).replace("{", "(").replace("}", ")")


# ---------------------------------------------------------------------------
# Subskrip dan superskrip di kalimat biasa: CO_{2}, m^{2}
# ---------------------------------------------------------------------------
RE_SKRIP_SEBARIS = re.compile(r"([_^])\{([^{}\n]*)\}")
