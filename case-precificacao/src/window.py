"""Item 4.3 – recorrência de aprovações na janela móvel de 30 dias."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

GROUP = ["_k_cli", "_k_mat", "_k_exp"]


def eligible_mask(df: pd.DataFrame) -> pd.Series:
    """Cotação aprovada dos tipos Banda ou PrecoFixo (valores literais, comparação sem caixa)."""
    aprovada = df[C.COL_STATUS].astype("string").str.strip().str.casefold() == C.STATUS_APROVADA
    tipo_ok = df[C.COL_TIPO].astype("string").str.strip().str.casefold().isin(C.TIPOS_ESCOPO)
    return (aprovada & tipo_ok).fillna(False).astype(bool)


def add_window_features(df: pd.DataFrame, window_days: int = C.JANELA_DIAS) -> pd.DataFrame:
    """Para cada linha, considera as linhas ELEGÍVEIS do mesmo (cliente, material, expedição) com
    Dt. Criação Sol. em [d - window_days, d)  -> estritamente anteriores ao dia da própria linha
    (exclui a linha em análise e qualquer cotação criada no mesmo dia).

    - Qtd: nº de cotações elegíveis na janela (0 se nenhuma).
    - Soma: soma de 'Var. Preço Proposto' dessas cotações; nulos contam como 0 (0 se nenhuma).
    Implementação vetorizada por grupo (somas acumuladas + searchsorted), O(n log n).
    """
    n = len(df)
    qtd = np.zeros(n, dtype="int64")
    soma = np.zeros(n, dtype="float64")

    elig = eligible_mask(df).to_numpy(dtype=float)
    var = df[C.COL_VAR].fillna(0.0).to_numpy(dtype=float)
    dates = df[C.COL_DATA].to_numpy(dtype="datetime64[D]")
    delta = np.timedelta64(window_days, "D")

    for idx in df.groupby(GROUP, dropna=False).indices.values():
        idx = np.asarray(idx)
        order = np.argsort(dates[idx], kind="stable")
        ii = idx[order]
        d = dates[ii]
        e = elig[ii]
        cum_q = np.concatenate([[0.0], np.cumsum(e)])
        cum_s = np.concatenate([[0.0], np.cumsum(e * var[ii])])
        hi = np.searchsorted(d, d, side="left")          # linhas com data <  d
        lo = np.searchsorted(d, d - delta, side="left")  # linhas com data >= d - 30
        qtd[ii] = (cum_q[hi] - cum_q[lo]).round().astype("int64")
        soma[ii] = cum_s[hi] - cum_s[lo]

    out = df.copy()
    out[C.NEW_QTD_30D] = qtd
    out[C.NEW_SOMA_30D] = np.round(soma, 6)
    # Auditoria: base começa em dt_min, logo a janela é incompleta quando d - 30 < dt_min
    out["flag_janela_incompleta"] = (out[C.COL_DATA] - pd.Timedelta(days=window_days)) < out[C.COL_DATA].min()
    return out


def naive_window(df: pd.DataFrame, window_days: int = C.JANELA_DIAS) -> pd.DataFrame:
    """Implementação ingênua O(n²), usada apenas para validar a vetorizada."""
    el = eligible_mask(df)
    res = []
    for i, r in df.iterrows():
        m = (el
             & (df["_k_cli"] == r["_k_cli"]) & (df["_k_mat"] == r["_k_mat"]) & (df["_k_exp"] == r["_k_exp"])
             & (df[C.COL_DATA] < r[C.COL_DATA])
             & (df[C.COL_DATA] >= r[C.COL_DATA] - pd.Timedelta(days=window_days)))
        res.append((int(m.sum()), float(df.loc[m, C.COL_VAR].fillna(0).sum())))
    return pd.DataFrame(res, columns=["q", "s"], index=df.index)
