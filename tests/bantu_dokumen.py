"""Teks seluruh dokumen (paragraf dan sel tabel, urut kemunculan) untuk membandingkan hasil sebelum dan sesudah."""
import io

import docx
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run

import rumus


def teks_paragraf(p):
    """Seperti p.text, tetapi rumus Equation ikut terbaca dalam penulisan ringkasnya."""
    if p._p.find(f".//{rumus.M}oMath") is None:
        return p.text
    bagian = []
    for x in p._p:
        if x.tag == f"{rumus.M}oMath":
            bagian.append(rumus.ke_teks(rumus.dari_omml(x)))
        elif x.tag.endswith("}r"):
            bagian.append(Run(x, p).text)
    return "".join(bagian)


def teks_dokumen(docx_bytes):
    dok = docx.Document(io.BytesIO(docx_bytes))
    baris = []
    for el in dok.element.body.iterchildren():
        if el.tag.endswith("}p"):
            baris.append(teks_paragraf(Paragraph(el, dok)))
        elif el.tag.endswith("}tbl"):
            for r in Table(el, dok).rows:
                baris.append(" | ".join(c.text for c in r.cells))
    return "\n".join(baris)
