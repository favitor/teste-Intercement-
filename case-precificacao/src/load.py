"""Leitura e padronização das duas fontes (COTAÇÕES e SalesForce)."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C

log = logging.getLogger(__name__)


def find_header_row(path: Path, sheet: str, marker: str = C.HEADER_MARKER, scan_rows: int = 50) -> int:
    """Localiza (0-based) a linha do cabeçalho procurando o nome de uma coluna conhecida."""
    head = pd.read_excel(path, sheet_name=sheet, header=None, nrows=scan_rows, dtype=str)
    for i, row in head.iterrows():
        if marker in [str(v).strip() for v in row.values]:
            return int(i)
    raise ValueError(f"Cabeçalho com '{marker}' não encontrado nas primeiras {scan_rows} linhas de '{sheet}'.")


def norm_code(s: pd.Series, width: int | None = None) -> pd.Series:
    """Padroniza códigos como texto: sem espaços, sem sufixo '.0', opcionalmente com zeros à esquerda."""
    s = s.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)
    s = s.mask(s.isin(["", "nan", "NaN", "None"]), pd.NA)
    if width:
        s = s.mask(s.notna(), s.str.zfill(width))
    return s


def to_number(s: pd.Series) -> pd.Series:
    """Converte texto em número aceitando vírgula decimal (e ponto como milhar)."""
    s = s.astype("string").str.strip()
    both = s.str.contains(",", na=False) & s.str.contains(r"\.", na=False)
    s = s.mask(both, s.str.replace(".", "", regex=False)).str.replace(",", ".", regex=False)
    return pd.to_numeric(s, errors="coerce")


def parse_date(s: pd.Series) -> pd.Series:
    """Datas dd/mm/aaaa (texto) ou datetime nativo do Excel; devolve datetime64 normalizado (sem hora)."""
    s = s.astype("string").str.strip()
    d = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    fallback = pd.to_datetime(s.where(d.isna()), errors="coerce")
    return d.fillna(fallback).dt.normalize()


def load_cotacoes(path: Path) -> pd.DataFrame:
    hdr = find_header_row(path, C.COT_SHEET)
    log.info("Cotações: cabeçalho na linha %d (1-based)", hdr + 1)
    df = pd.read_excel(path, sheet_name=C.COT_SHEET, header=hdr, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all").reset_index(drop=True)
    df.insert(0, "_linha_excel", df.index + hdr + 2)  # linha original na planilha (auditoria)

    # Textos: remove espaços das bordas
    text_cols = [c for c in df.columns if c not in ("_linha_excel",)]
    for c in text_cols:
        df[c] = df[c].astype("string").str.strip()

    # Tipos
    df[C.COL_DATA] = parse_date(df[C.COL_DATA])
    if df[C.COL_DATA].isna().any():
        raise ValueError(f"{df[C.COL_DATA].isna().sum()} datas inválidas em '{C.COL_DATA}'.")
    if "Última Ação em" in df.columns:
        df["Última Ação em"] = pd.to_datetime(df["Última Ação em"], errors="coerce")
    for c in ("Preço Atual", "Preço Proposto", C.COL_VAR):
        df[c] = to_number(df[c])

    # Chaves padronizadas (colunas internas, não exportadas)
    df["_k_id"] = norm_code(df[C.COL_ID], 10)
    df["_k_mat"] = norm_code(df[C.COL_MATERIAL_COT])
    df["_k_exp"] = norm_code(df[C.COL_EXPED]).str.upper()
    df["_k_cli"] = norm_code(df[C.COL_CLIENTE])
    return df


def load_salesforce(path: Path) -> tuple[pd.DataFrame, dict]:
    """Lê a base 2 do SalesForce e remove linhas em branco (o arquivo vai até o limite do Excel)."""
    hdr = find_header_row(path, C.SF_SHEET)
    usecols = [C.COL_ID, C.COL_MATERIAL_SF, C.COL_EXPED, "Frete Comercial", "Chapa", C.COL_TIPO]
    raw = pd.read_excel(path, sheet_name=C.SF_SHEET, header=hdr, dtype=str, usecols=usecols)
    raw.columns = [str(c).strip() for c in raw.columns]
    stats = {"sf_linhas_lidas": len(raw)}

    sf = pd.DataFrame({
        "_k_id": norm_code(raw[C.COL_ID], 10),
        "_k_mat": norm_code(raw[C.COL_MATERIAL_SF]),
        "_k_exp": norm_code(raw[C.COL_EXPED]).str.upper(),
        "Frete Comercial": to_number(raw["Frete Comercial"]),
        "Chapa": to_number(raw["Chapa"]),
    })
    # Linha sem qualquer componente da chave = linha em branco / sem uso (mesmo que Frete/Chapa venham como 0)
    keycols = ["_k_id", "_k_mat", "_k_exp"]
    valid = sf[keycols].notna().all(axis=1)
    partial = sf[keycols].notna().any(axis=1) & ~valid  # chave parcial: não cruzável, descartada e contada
    stats["sf_linhas_em_branco_descartadas"] = int((~valid & ~partial).sum())
    stats["sf_linhas_chave_incompleta_descartadas"] = int(partial.sum())
    stats["sf_linhas_sem_chave_descartadas"] = int((~valid).sum())
    sf = sf[valid].reset_index(drop=True)
    stats["sf_linhas_validas"] = len(sf)
    log.info("SalesForce: %d lidas, %d descartadas (sem chave), %d válidas",
             stats["sf_linhas_lidas"], stats["sf_linhas_sem_chave_descartadas"], stats["sf_linhas_validas"])
    return sf, stats
