"""Teste da janela de 30 dias com caso construído à mão."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402
from src.window import add_window_features, naive_window  # noqa: E402


def _case():
    rows = [  # cliente, data, status, tipo, var
        ("A", "2026-06-01", "Aprovada", "Banda", -1.0),       # r0
        ("A", "2026-06-10", "Aprovada", "PrecoFixo", -2.0),   # r1
        ("A", "2026-06-10", "Aprovada", "Banda", -3.0),       # r2 (mesmo dia de r1)
        ("A", "2026-06-15", "Rejeitada", "Banda", -4.0),      # r3 (não elegível)
        ("A", "2026-06-20", "Aprovada", "Prazo", -5.0),       # r4 (tipo fora do escopo)
        ("A", "2026-07-01", "Aprovada", "Banda", None),       # r5 (Var nula, elegível)
        ("A", "2026-07-02", "Aprovada", "Banda", -1.0),       # r6
        ("B", "2026-06-12", "Aprovada", "Banda", -9.0),       # r7 (outro cliente)
    ]
    df = pd.DataFrame(rows, columns=["_k_cli", C.COL_DATA, C.COL_STATUS, C.COL_TIPO, C.COL_VAR])
    df[C.COL_DATA] = pd.to_datetime(df[C.COL_DATA])
    df["_k_mat"], df["_k_exp"] = "1296", "B117"
    return df


def test_window_hand_checked():
    out = add_window_features(_case())
    esperado_q = [0, 1, 1, 3, 3, 3, 3, 0]
    esperado_s = [0, -1, -1, -6, -6, -6, -5, 0]
    assert out[C.NEW_QTD_30D].tolist() == esperado_q
    assert out[C.NEW_SOMA_30D].tolist() == esperado_s


def test_vectorized_equals_naive():
    df = _case()
    out = add_window_features(df)
    nv = naive_window(df)
    assert out[C.NEW_QTD_30D].tolist() == nv["q"].tolist()
    assert out[C.NEW_SOMA_30D].tolist() == nv["s"].tolist()


def test_zero_not_null():
    out = add_window_features(_case())
    assert out[C.NEW_QTD_30D].notna().all() and out[C.NEW_SOMA_30D].notna().all()
