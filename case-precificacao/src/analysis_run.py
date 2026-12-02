"""Parte 2 – orquestra tabelas, Excel de análises, gráficos e relatório PDF."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from . import analysis as A
from .analysis_excel import write_analises
from .report_pdf import build_pdf, dissertativa, facts, make_charts

log = logging.getLogger(__name__)


def run_part2(base_path: Path, out_dir: Path) -> None:
    df = A.load_base(base_path)
    stats = json.loads((out_dir / "log_tratamento.json").read_text(encoding="utf-8"))
    aud = __import__("pandas").read_excel(base_path, sheet_name="Auditoria")
    df["flag_janela_incompleta"] = aud["flag_janela_incompleta"].to_numpy()

    t51l, t51n = A.q51(df, normalizado=False), A.q51(df, normalizado=True)
    t52, t53, t54, unit = A.q52(df), A.q53(df), A.q54(df), A.unit_check(df)

    charts = make_charts(df, t51l, t51n, t52, t53, t54, out_dir / "graficos")
    tabs = dict(t51l=t51l, t51n=t51n, t52=t52, t53=t53, t54=t54)
    fct = facts(df, t51l, t51n, t52, t53, t54, stats, unit)
    write_analises(out_dir / "analises_5_1_a_5_4.xlsx", t51l, t51n, t52, t53, t54, unit, dissertativa(fct))
    build_pdf(out_dir / "relatorio_analises.pdf", df, tabs, charts, stats, unit)
    log.info("Parte 2 concluída: analises_5_1_a_5_4.xlsx e relatorio_analises.pdf em %s", out_dir)
