"""Testes da deduplicação do SalesForce e do cruzamento."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.merge import (STATUS_SEM_MATCH, STATUS_ZERO, dedupe_salesforce, merge_frete_chapa)  # noqa: E402


def _sf():
    k = dict(_k_id="0000000001", _k_mat="1296", _k_exp="B117")
    return pd.DataFrame([
        {**k, "Frete Comercial": 0.0, "Chapa": 0.0},          # divergente: placeholder 0
        {**k, "Frete Comercial": -95.9, "Chapa": 21.6},       # divergente: valor real (+ Chapa)
        {**k, "_k_id": "0000000002", "Frete Comercial": 0.0, "Chapa": 0.0},   # duplicata exata
        {**k, "_k_id": "0000000002", "Frete Comercial": 0.0, "Chapa": 0.0},
    ])


def test_dedupe_rule_and_no_row_growth():
    dd, st = dedupe_salesforce(_sf())
    assert len(dd) == 2 and st["sf_duplicatas_exatas_removidas"] == 1
    r1 = dd[dd._k_id == "0000000001"].iloc[0]
    assert r1["Frete Comercial"] == -95.9 and r1["Chapa"] == 21.6 and r1["flag_frete_divergente"]
    cot = pd.DataFrame({"_k_id": ["0000000001", "0000000002", "0000000003", "0000000001"],
                        "_k_mat": "1296", "_k_exp": "B117"})
    m, _ = merge_frete_chapa(cot, dd)
    assert len(m) == len(cot)
    assert m.loc[2, "status_frete"] == STATUS_SEM_MATCH and np.isnan(m.loc[2, "Frete Comercial"])
    assert m.loc[1, "status_frete"] == STATUS_ZERO and m.loc[1, "Frete Comercial"] == 0
