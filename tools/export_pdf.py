"""export_pdf.py: exporta o deck em PDF com o nome exigido pelo case: [nome do trio]-case-hashathon.pdf.

Usa o PowerPoint (fiel à Trebuchet MS). Roda a conferência antes e avisa se houver falhas (não bloqueia, para permitir
rascunhos). Saída em deck/build/entrega/.

Uso:
    python tools/export_pdf.py --trio "Nome do Trio" [--deck deck/build/x.pptx] [--sem-qa]
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from pptx_map import latest_deck  # noqa: E402


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def export(deck: Path, trio: str) -> Path:
    import win32com.client
    out_dir = ROOT / "deck" / "build" / "entrega"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf = out_dir / f"{slug(trio)}-case-hashathon.pdf"
    app = win32com.client.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(str(deck.resolve()), ReadOnly=-1, Untitled=0, WithWindow=0)
    try:
        pres.SaveCopyAs(str(pdf.resolve()), 32)  # ppSaveAsPDF
        n = pres.Slides.Count
    finally:
        pres.Close()
        try:
            if app.Presentations.Count == 0:
                app.Quit()
        except Exception:  # noqa: BLE001
            pass
    print(f"PDF: {pdf.relative_to(ROOT)} ({n} páginas, {pdf.stat().st_size / 1e6:.1f} MB)")
    return pdf


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trio", required=True)
    ap.add_argument("--deck", default=None)
    ap.add_argument("--sem-qa", action="store_true")
    a = ap.parse_args(argv)
    deck = Path(a.deck) if a.deck else latest_deck()
    if not a.sem_qa:
        import qa
        rep = qa.run(deck, None, False)
        md = qa.write_report(rep)
        print(f"conferência: {rep['falhas']} falha(s), {rep['avisos']} aviso(s) → {md.relative_to(ROOT)}")
        if rep["falhas"]:
            print("ATENÇÃO: o deck tem falhas; o PDF sai como rascunho.")
    export(deck, a.trio)
    return 0


if __name__ == "__main__":
    sys.exit(main())
