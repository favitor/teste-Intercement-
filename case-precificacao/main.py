"""Ponto de entrada: python main.py  (Parte 1 + análises da Parte 2)."""
import argparse
import logging
from pathlib import Path

from src import config as C
from src.pipeline import run_part1


def _find(pattern: str) -> Path:
    hits = sorted(C.DATA_DIR.glob(pattern))
    if not hits:
        raise SystemExit(f"Arquivo '{pattern}' não encontrado em {C.DATA_DIR}. Use --cotacoes/--salesforce.")
    return hits[0]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Case Cientista de Dados e Performance")
    ap.add_argument("--cotacoes", type=Path, help="xlsx de COTAÇÕES (default: data/COTA*.xlsx)")
    ap.add_argument("--salesforce", type=Path, help="xlsx do SalesForce (default: data/SalesForce*.xlsx)")
    ap.add_argument("--out", type=Path, default=C.OUTPUT_DIR)
    ap.add_argument("--skip-validation", action="store_true", help="pula a checagem contra a janela ingênua")
    ap.add_argument("--only-part1", action="store_true", help="não gera as análises da Parte 2")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")

    base = run_part1(a.cotacoes or _find("COTA*.xlsx"), a.salesforce or _find("SalesForce*.xlsx"),
                     a.out, validate=not a.skip_validation)
    if not a.only_part1:
        from src.analysis_run import run_part2
        run_part2(base, a.out)
