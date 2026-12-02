"""Parte 1 – orquestra carga, cruzamento, janela de 30 dias e exportação."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from . import config as C
from .export import export_base
from .load import load_cotacoes, load_salesforce
from .merge import dedupe_salesforce, merge_frete_chapa
from .window import add_window_features, naive_window

log = logging.getLogger(__name__)


def run_part1(cotacoes: Path, salesforce: Path, out_dir: Path, validate: bool = True) -> Path:
    cot = load_cotacoes(cotacoes)
    sf, st_load = load_salesforce(salesforce)
    sf_dedup, st_dedup = dedupe_salesforce(sf)
    df, st_merge = merge_frete_chapa(cot, sf_dedup)
    df = add_window_features(df)

    if validate:  # confere a versão vetorizada contra a ingênua em TODAS as linhas
        nv = naive_window(df)
        assert (nv["q"].to_numpy() == df[C.NEW_QTD_30D].to_numpy()).all(), "Qtd 30d diverge da versão ingênua"
        assert abs(nv["s"].to_numpy() - df[C.NEW_SOMA_30D].to_numpy()).max() < 1e-6, "Soma 30d diverge"
        log.info("Validação da janela 30d contra implementação ingênua: OK (%d linhas)", len(df))

    assert df[C.NEW_QTD_30D].notna().all() and df[C.NEW_SOMA_30D].notna().all()
    out = out_dir / "base_consolidada.xlsx"
    export_base(df, out)

    stats = {**st_load, **st_dedup, **st_merge,
             "janela_incompleta_linhas": int(df["flag_janela_incompleta"].sum()),
             "periodo": [str(df[C.COL_DATA].min().date()), str(df[C.COL_DATA].max().date())]}
    (out_dir / "log_tratamento.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Resumo do tratamento: %s", stats)
    return out
