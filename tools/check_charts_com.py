"""check_charts_com.py: abre um .pptx no PowerPoint (COM) sem alertas e testa, gráfico a gráfico,
se a planilha embutida abre ("Editar dados") e se não há vínculo externo.

Uso: python tools/check_charts_com.py deck/build/teste-fase2/teste-fase2.pptx [--slides 8,9]
"""
from __future__ import annotations

import sys
from pathlib import Path

import win32com.client


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    src = str(Path(argv[0]).resolve())
    slides = [int(x) for x in argv[2].split(",")] if len(argv) > 2 and argv[1] == "--slides" else None
    app = win32com.client.Dispatch("PowerPoint.Application")
    app.DisplayAlerts = 1  # ppAlertsNone: nenhum diálogo (um pedido de reparo falharia o Open)
    # só leitura: o teste não salva nada e assim não briga com o OneDrive nem com o arquivo aberto em outro lugar
    pres = app.Presentations.Open(src, ReadOnly=-1, Untitled=0, WithWindow=0)
    ok = True
    try:
        print(f"abriu sem reparo: {pres.FullName}")
        for i in range(1, pres.Slides.Count + 1):
            if slides and i not in slides:
                continue
            for sh in pres.Slides(i).Shapes:
                if sh.HasChart != -1:
                    continue
                ch = sh.Chart
                cd = ch.ChartData
                try:
                    # abre a planilha embutida (Editar dados). Não usar cd.Activate(): depois do primeiro wb.Close() ele trava
                    # na segunda chamada (visto em 16/11/2026); ActivateChartDataWindow abre a mesma planilha sem travar.
                    cd.ActivateChartDataWindow()
                    wb = cd.Workbook
                    ws = wb.Worksheets(1)
                    ur = ws.UsedRange
                    linked = cd.IsLinked
                    print(f"  slide {i} {sh.Name!r}: Editar dados OK, {ur.Rows.Count} linhas x {ur.Columns.Count} colunas, "
                          f"vínculo externo={'sim' if linked else 'não'}, séries={ch.SeriesCollection().Count}")
                    wb.Close()
                except Exception as e:  # noqa: BLE001
                    ok = False
                    print(f"  slide {i} {sh.Name!r}: FALHA ao editar dados: {e}")
    finally:
        pres.Close()
        if app.Presentations.Count == 0:
            app.Quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
