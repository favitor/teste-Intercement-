"""Parte 2 – tabelas dos itens 5.1 a 5.4, calculadas a partir da base consolidada (item 4.4)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C
from .merge import STATUS_SEM_MATCH, STATUS_ZERO, STATUS_COM_FRETE

CLI = C.COL_CLIENTE
REG = "Região"
GES = "Gestão de Vendas"
SLICES = [("Total", None), ("Região", REG), ("Gestão de Vendas", GES)]
ORDEM_CONDICAO = ["Cai", "Cresce", "Churn", "Igual", "Novo"]
TOP_N = 10


def load_base(path: Path) -> pd.DataFrame:
    """Lê a base consolidada (aba 'Base consolidada') e a aba Auditoria (status_frete)."""
    dtypes = {C.COL_ID: str, CLI: str, C.COL_MATERIAL_COT: str, C.COL_EXPED: str}
    df = pd.read_excel(path, sheet_name="Base consolidada", dtype=dtypes)
    aud = pd.read_excel(path, sheet_name="Auditoria", dtype={C.COL_ID: str})
    assert len(aud) == len(df)
    df["status_frete"] = aud["status_frete"].to_numpy()  # mesma ordem de linhas da base
    df["_aprovada"] = df[C.COL_STATUS].str.strip().str.casefold().eq(C.STATUS_APROVADA)
    return df


def _slice_iter(df: pd.DataFrame):
    for nome, col in SLICES:
        yield nome, col


def _group_cols(col):
    return [CLI] if col is None else [col, CLI]


def _topn_by_group(g: pd.DataFrame, col: str | None, sort_cols: list[str], asc: list[bool]) -> pd.DataFrame:
    g = g.sort_values(([col] if col else []) + sort_cols + [CLI], ascending=([True] if col else []) + asc + [True])
    if col:
        g["Posição"] = g.groupby(col).cumcount() + 1
    else:
        g["Posição"] = np.arange(1, len(g) + 1)
    g = g[g["Posição"] <= TOP_N].copy()
    g.insert(0, "Recorte", "Total" if col is None else col)
    g.insert(1, "Grupo", "Total" if col is None else g[col])
    return g.drop(columns=[col] if col else [])


# ---------------------------------------------------------------- 5.1
def q51(df: pd.DataFrame, normalizado: bool) -> pd.DataFrame:
    """Maiores concessões de desconto acumuladas (cotações Aprovadas com 'Var. Preço Proposto' informada).

    Desconto = -Var (reduções positivas; aumentos entram negativos => soma LÍQUIDA).
    'normalizado' ordena por R$/t (Embalagem Saco x 20); caso contrário, soma literal do campo.
    """
    a = df[df["_aprovada"] & df[C.COL_VAR].notna()].copy()
    fator = np.where(a[C.COL_EMBALAGEM].str.contains("Saco", case=False, na=False), C.SACOS_POR_TONELADA, 1)
    a["desc_lit"] = -a[C.COL_VAR]
    a["desc_bruto"] = a["desc_lit"].clip(lower=0)
    a["desc_norm"] = a["desc_lit"] * fator
    out = []
    for _, col in _slice_iter(df):
        keys = _group_cols(col)
        g = a.groupby(keys).agg(liq=("desc_lit", "sum"), bruto=("desc_bruto", "sum"),
                                norm=("desc_norm", "sum"), qtd_aprov=("desc_lit", "size")).reset_index()
        tot = df.groupby(keys).size().rename("qtd_solic").reset_index()
        g = g.merge(tot, on=keys, how="left")
        key = "norm" if normalizado else "liq"
        out.append(_topn_by_group(g, col, [key, "qtd_aprov"], [False, False]))
    res = pd.concat(out, ignore_index=True)
    return res.rename(columns={
        CLI: "Código do Cliente", "liq": "Desconto líquido (R$, soma literal)",
        "bruto": "Desconto bruto (R$, só reduções)", "norm": "Desconto líquido normalizado (R$/t)",
        "qtd_aprov": "Qtd. cotações aprovadas c/ desconto", "qtd_solic": "Qtd. solicitações (todos os status)",
    })[["Recorte", "Grupo", "Posição", "Código do Cliente", "Desconto líquido (R$, soma literal)",
        "Desconto líquido normalizado (R$/t)", "Desconto bruto (R$, só reduções)",
        "Qtd. cotações aprovadas c/ desconto", "Qtd. solicitações (todos os status)"]]


# ---------------------------------------------------------------- 5.2
def q52(df: pd.DataFrame) -> pd.DataFrame:
    """Ranking pelo PICO da métrica 4.3.1 (Qtd. cotações aprovadas 30d) por cliente.

    Desempates: (1) maior desconto acumulado na linha do pico (Soma 4.3.2 mais negativa),
    (2) maior nº de cotações elegíveis (Banda/PrecoFixo aprovadas) no período, (3) código do cliente.
    """
    d = df.copy()
    tipo = d[C.COL_TIPO].astype("string").str.strip().str.casefold()
    d["_elig"] = d["_aprovada"] & tipo.isin(C.TIPOS_ESCOPO).fillna(False)
    frames = []
    for _, col in _slice_iter(d):
        keys = _group_cols(col)
        peak = (d.sort_values(keys + [C.NEW_QTD_30D, C.NEW_SOMA_30D, C.COL_DATA],
                              ascending=[True] * len(keys) + [False, True, True])
                .drop_duplicates(keys)[keys + [C.NEW_QTD_30D, C.NEW_SOMA_30D, C.COL_DATA,
                                               C.COL_MATERIAL_COT, C.COL_EXPED]])
        el = d.groupby(keys)["_elig"].sum().rename("elig").reset_index()
        g = peak.merge(el, on=keys)
        t = _topn_by_group(g, col, [C.NEW_QTD_30D, C.NEW_SOMA_30D, "elig"], [False, True, False])
        # Empate no corte: há mais clientes com o mesmo pico do 10º colocado do que vagas restantes
        t["Empate no corte"] = False
        grupos = [("Total", g)] if col is None else list(g.groupby(col))
        for nome, f in grupos:
            if len(f) <= TOP_N:
                continue
            corte = f[C.NEW_QTD_30D].sort_values(ascending=False).iloc[TOP_N - 1]
            candidatos = int((f[C.NEW_QTD_30D] == corte).sum())
            vagas = TOP_N - int((f[C.NEW_QTD_30D] > corte).sum())
            if candidatos > vagas:
                t.loc[(t["Grupo"] == nome) & (t[C.NEW_QTD_30D] == corte), "Empate no corte"] = True
        frames.append(t)
    res = pd.concat(frames, ignore_index=True)
    return res.rename(columns={
        CLI: "Código do Cliente", C.NEW_QTD_30D: "Qtd. aprovadas 30d (pico)",
        C.NEW_SOMA_30D: "Soma variação 30d no pico (R$)", C.COL_DATA: "Data do pico",
        C.COL_MATERIAL_COT: "Material (pico)", C.COL_EXPED: "Expedição (pico)",
        "elig": "Cotações elegíveis no período",
    })[["Recorte", "Grupo", "Posição", "Código do Cliente", "Qtd. aprovadas 30d (pico)",
        "Soma variação 30d no pico (R$)", "Data do pico", "Material (pico)", "Expedição (pico)",
        "Cotações elegíveis no período", "Empate no corte"]]


# ---------------------------------------------------------------- 5.3
def q53(df: pd.DataFrame) -> pd.DataFrame:
    cond = df["Cliente Condição"].astype("string").str.strip().fillna("Não informado")
    d = df.assign(_cond=cond)
    ap = d[d["_aprovada"]].groupby("_cond").size()
    tot = d.groupby("_cond").size()
    ordem = [c for c in ORDEM_CONDICAO if c in tot.index] + [c for c in tot.index if c not in ORDEM_CONDICAO]
    res = pd.DataFrame({"Cliente Condição": ordem,
                        "Qtd. cotações aprovadas": [int(ap.get(c, 0)) for c in ordem],
                        "Qtd. solicitações (todos os status)": [int(tot.get(c, 0)) for c in ordem]})
    return res


# ---------------------------------------------------------------- 5.4
def _cif(df):
    return df[df[C.COL_INCOTERM].astype("string").str.strip().str.upper().eq("CIF")]


def _table54(sub: pd.DataFrame) -> pd.DataFrame:
    g = sub.groupby(C.COL_EXPED)
    res = pd.DataFrame({
        "Total cotações CIF": g.size(),
        "Frete = 0 (informado)": g["status_frete"].apply(lambda s: int((s == STATUS_ZERO).sum())),
        "Sem informação de frete (sem correspondência SalesForce)":
            g["status_frete"].apply(lambda s: int((s == STATUS_SEM_MATCH).sum())),
        "Frete informado (diferente de 0)": g["status_frete"].apply(lambda s: int((s == STATUS_COM_FRETE).sum())),
    }).reset_index().rename(columns={C.COL_EXPED: "Expedição"})
    return res.sort_values(["Frete = 0 (informado)", "Total cotações CIF"], ascending=False).reset_index(drop=True)


def q54(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    cif = _cif(df)
    todas = _table54(cif)
    aprov = _table54(cif[cif["_aprovada"]])
    inc = df[df[C.COL_INCOTERM].astype("string").str.strip().str.casefold().str.startswith("sem informa").fillna(False)]
    g = inc.groupby(C.COL_EXPED)
    desc = pd.DataFrame({
        "Total cotações (Incoterm não informado)": g.size(),
        "Sem correspondência no SalesForce": g["status_frete"].apply(lambda s: int((s == STATUS_SEM_MATCH).sum())),
        "Frete = 0 (informado)": g["status_frete"].apply(lambda s: int((s == STATUS_ZERO).sum())),
    }).reset_index().rename(columns={C.COL_EXPED: "Expedição"}).sort_values(
        "Total cotações (Incoterm não informado)", ascending=False)
    casos = cif[cif["status_frete"] == STATUS_SEM_MATCH][
        [C.COL_ID, C.COL_MATERIAL_COT, C.COL_EXPED, CLI, C.COL_DATA, C.COL_STATUS, C.COL_TIPO]]
    return {"cif_todas": todas, "cif_aprovadas": aprov, "incoterm_desconhecido": desc, "casos_sem_info": casos}


def unit_check(df: pd.DataFrame) -> dict:
    """Evidência para a premissa 1 t = 20 sacos: razão entre preços medianos Tonelada/Saco."""
    p = df[df["Preço Atual"].notna()]
    ton = p[p[C.COL_EMBALAGEM].str.contains("Tonelada", na=False)]["Preço Atual"].median()
    sac = p[p[C.COL_EMBALAGEM].str.contains("Saco", na=False)]["Preço Atual"].median()
    return {"mediana_tonelada": float(ton), "mediana_saco": float(sac), "razao": float(ton / sac)}
