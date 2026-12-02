"""Deduplicação do SalesForce e cruzamento com COTAÇÕES (itens 4.1 e 4.2)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

KEY = ["_k_id", "_k_mat", "_k_exp"]

STATUS_SEM_MATCH = "Sem correspondência no SalesForce"
STATUS_ZERO = "Frete = 0 (informado)"
STATUS_COM_FRETE = "Frete informado (diferente de 0)"
STATUS_MATCH_NULO = "Correspondência sem valor de frete"


def dedupe_salesforce(sf: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Regra de deduplicação (chave = ID SAP + Material + Cód. Expedição):

    1. Linhas com chave E valores (Frete, Chapa) idênticos são duplicatas exatas -> mantém 1.
    2. Chaves ainda repetidas têm valores divergentes -> mantém a linha com MAIOR |Frete Comercial|
       (desempate: maior Chapa). Chapa vem da MESMA linha do frete escolhido (consistência).
       Racional: nos divergentes observados, o conflito é sempre entre um valor "real" e um
       placeholder (0 ou -0,12); descartar o valor real subestimaria o frete embutido no preço CIF.
    """
    stats = {"sf_validas_antes_dedup": len(sf)}
    sf = sf.copy()
    sf["_abs_frete"] = sf["Frete Comercial"].abs()

    # Chaves com valores divergentes (antes de qualquer remoção) -> flag de auditoria
    g = sf.groupby(KEY, dropna=False)
    div = (g["Frete Comercial"].transform("nunique") > 1) | (g["Chapa"].transform("nunique") > 1)
    div_keys = sf.loc[div, KEY].drop_duplicates().assign(flag_frete_divergente=True)

    exact = sf.drop_duplicates(subset=KEY + ["Frete Comercial", "Chapa"])
    stats["sf_duplicatas_exatas_removidas"] = len(sf) - len(exact)

    ordered = exact.sort_values(KEY + ["_abs_frete", "Chapa"], ascending=[True] * 3 + [False, False],
                                na_position="last")
    dedup = ordered.drop_duplicates(subset=KEY, keep="first")
    stats["sf_chaves_divergentes_resolvidas"] = len(exact) - len(dedup)
    stats["sf_chaves_unicas"] = len(dedup)

    dedup = dedup.drop(columns="_abs_frete").merge(div_keys, on=KEY, how="left")
    dedup["flag_frete_divergente"] = dedup["flag_frete_divergente"].fillna(False).astype(bool)
    assert not dedup.duplicated(KEY).any()
    return dedup.reset_index(drop=True), stats


def merge_frete_chapa(cot: pd.DataFrame, sf_dedup: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    n0 = len(cot)
    sf_cols = KEY + [C.NEW_FRETE, C.NEW_CHAPA, "flag_frete_divergente"]
    m = cot.merge(sf_dedup[sf_cols], on=KEY, how="left", validate="m:1", indicator=True)
    assert len(m) == n0, "O cruzamento alterou o número de linhas de COTAÇÕES!"

    matched = m["_merge"] == "both"
    m["flag_frete_divergente"] = m["flag_frete_divergente"].fillna(False).astype(bool)
    m["status_frete"] = np.select(
        [~matched, matched & m[C.NEW_FRETE].isna(), matched & (m[C.NEW_FRETE] == 0)],
        [STATUS_SEM_MATCH, STATUS_MATCH_NULO, STATUS_ZERO],
        default=STATUS_COM_FRETE,
    )
    m = m.drop(columns="_merge")
    stats = {"cot_linhas": n0, "cot_com_correspondencia": int(matched.sum()),
             "cot_sem_correspondencia": int((~matched).sum())}
    return m, stats
