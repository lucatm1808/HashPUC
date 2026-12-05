"""render.py: renderiza um .pptx em PNG (um por slide) e, opcionalmente, em PDF.

Usa o PowerPoint do Windows via COM (fiel à Trebuchet MS). Nunca grava no .pptx de entrada.

Uso:
    python tools/render.py deck/Layout-Padrao-Hashathon.pptx [--out DIR] [--pdf] [--width 1920] [--slides 2,3]

Saída padrão: DIR/slide-NN.png (e DIR/<nome>.pdf com --pdf). DIR padrão: deck/build/preview/<nome do pptx>/.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path


def _abs(p: str | Path) -> str:
    return str(Path(p).resolve())


def render(pptx_path: str | Path, out_dir: str | Path | None = None, pdf: bool = False,
           width: int = 1920, slides: list[int] | None = None, quiet: bool = False) -> list[Path]:
    """Exporta os slides em PNG. Devolve a lista de arquivos gerados."""
    import pythoncom  # noqa: F401  (garante que pywin32 está instalado)
    import win32com.client

    src = Path(pptx_path).resolve()
    if not src.exists():
        raise FileNotFoundError(src)
    out = Path(out_dir) if out_dir else Path("deck/build/preview") / src.stem
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    app = win32com.client.Dispatch("PowerPoint.Application")
    # msoTrue = -1, msoFalse = 0. WithWindow=False evita abrir uma janela visível.
    pres = app.Presentations.Open(_abs(src), ReadOnly=-1, Untitled=0, WithWindow=0)
    generated: list[Path] = []
    try:
        sw = float(pres.PageSetup.SlideWidth)   # pontos
        sh = float(pres.PageSetup.SlideHeight)
        height = int(round(width * sh / sw))
        n = pres.Slides.Count
        wanted = slides or list(range(1, n + 1))
        for i in wanted:
            if i < 1 or i > n:
                raise ValueError(f"slide {i} fora do intervalo 1..{n}")
            target = out / f"slide-{i:02d}.png"
            pres.Slides(i).Export(_abs(target), "PNG", width, height)
            generated.append(target)
            if not quiet:
                print(f"  slide {i:02d} -> {target.name}")
        if pdf:
            pdf_path = out / f"{src.stem}.pdf"
            # ppSaveAsPDF = 32
            pres.SaveCopyAs(_abs(pdf_path), 32)
            generated.append(pdf_path)
            if not quiet:
                print(f"  pdf -> {pdf_path.name}")
    finally:
        pres.Close()
        # Fecha o PowerPoint só se não havia outra apresentação aberta pelo usuário.
        try:
            if app.Presentations.Count == 0:
                app.Quit()
        except Exception:
            pass
    return generated


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pptx")
    ap.add_argument("--out", default=None, help="pasta de saída")
    ap.add_argument("--pdf", action="store_true", help="também exporta um PDF")
    ap.add_argument("--width", type=int, default=1920, help="largura do PNG em pixels (padrão 1920)")
    ap.add_argument("--slides", default=None, help="lista de slides, ex. 2,3,6 (padrão: todos)")
    a = ap.parse_args(argv)
    slides = [int(s) for s in a.slides.split(",")] if a.slides else None
    t0 = time.time()
    files = render(a.pptx, a.out, a.pdf, a.width, slides)
    print(f"{len(files)} arquivo(s) em {files[0].parent} ({time.time() - t0:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
