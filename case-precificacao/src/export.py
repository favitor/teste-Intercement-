"""Item 4.4 – exporta a base consolidada (.xlsx) com abas de auditoria e dicionário."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import config as C

NEW_COLS = [C.NEW_FRETE, C.NEW_CHAPA, C.NEW_QTD_30D, C.NEW_SOMA_30D]
INTERNAL = ["_linha_excel", "_k_id", "_k_mat", "_k_exp", "_k_cli",
            "status_frete", "flag_frete_divergente", "flag_janela_incompleta"]

DICIONARIO = [
    (C.NEW_FRETE, "Frete Comercial do SalesForce (chave: ID SAP + Material + Cód. Expedição). Vazio = sem correspondência; 0 = frete informado igual a zero."),
    (C.NEW_CHAPA, "Chapa do SalesForce (mesma chave e mesma linha do frete escolhido na deduplicação). Vazio = sem correspondência."),
    (C.NEW_QTD_30D, "Nº de cotações Aprovadas dos tipos Banda/PrecoFixo, mesmo Cliente+Material+Expedição, com Dt. Criação Sol. em [d-30, d). 0 quando não há."),
    (C.NEW_SOMA_30D, "Soma de 'Var. Preço Proposto' das mesmas cotações (nulo = 0). 0 quando não há."),
    ("Aba Auditoria", "status_frete, flag_frete_divergente (chave com valores divergentes no SalesForce), flag_janela_incompleta (d-30 anterior ao início da base) e flag_tipo_fora_escopo / flag_var_nula."),
]


def build_audit(df: pd.DataFrame) -> pd.DataFrame:
    tipo = df[C.COL_TIPO].astype("string").str.strip().str.casefold()
    return pd.DataFrame({
        "Linha na planilha original": df["_linha_excel"],
        C.COL_ID: df[C.COL_ID], C.COL_MATERIAL_COT: df[C.COL_MATERIAL_COT], C.COL_EXPED: df[C.COL_EXPED],
        "status_frete": df["status_frete"],
        "flag_frete_divergente_sf": df["flag_frete_divergente"],
        "flag_janela_incompleta": df["flag_janela_incompleta"],
        "flag_tipo_fora_escopo": ~tipo.isin(C.TIPOS_ESCOPO).fillna(False),
        "flag_var_nula": df[C.COL_VAR].isna(),
    })


def export_base(df: pd.DataFrame, path: Path) -> list[str]:
    original_cols = [c for c in df.columns if c not in INTERNAL and c not in NEW_COLS]
    cols = original_cols + NEW_COLS
    base = df[cols].copy()
    # Frete/Chapa mantêm NaN (célula vazia) quando não há correspondência
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl", datetime_format="DD/MM/YYYY HH:MM:SS", date_format="DD/MM/YYYY") as xw:
        base.to_excel(xw, sheet_name="Base consolidada", index=False)
        build_audit(df).to_excel(xw, sheet_name="Auditoria", index=False)
        pd.DataFrame(DICIONARIO, columns=["Campo", "Descrição"]).to_excel(xw, sheet_name="Dicionário", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            for cell in ws[1]:
                cell.font = Font(name="Arial", bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F3864")
                cell.alignment = Alignment(wrap_text=True, vertical="center")
            for i, col in enumerate(ws.columns, start=1):
                width = min(max(len(str(col[0].value or "")) + 2, 12), 60)
                ws.column_dimensions[get_column_letter(i)].width = width
        ws = xw.book["Base consolidada"]
        hdr = {c.value: c.column for c in ws[1]}
        for name in (C.COL_DATA,):
            for r in range(2, ws.max_row + 1):
                ws.cell(r, hdr[name]).number_format = "DD/MM/YYYY"
        for name in ("Última Ação em",):
            if name in hdr:
                for r in range(2, ws.max_row + 1):
                    ws.cell(r, hdr[name]).number_format = "DD/MM/YYYY HH:MM:SS"
        # destaque das 4 colunas novas
        for name in NEW_COLS:
            ws.cell(1, hdr[name]).fill = PatternFill("solid", fgColor="C55A11")
    return cols
