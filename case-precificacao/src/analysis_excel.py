"""Gera o arquivo Excel de análises (itens 5.1 a 5.4).

Rankings 5.1/5.2 = valores (calculados em Python). Totais e percentuais de 5.3/5.4 = fórmulas do Excel.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864")
TOT_FILL = PatternFill("solid", fgColor="D9E1F2")
NOTE_FONT = Font(name=FONT, size=9, italic=True, color="595959")
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


def _title(ws, text, note=None):
    ws["A1"] = text
    ws["A1"].font = Font(name=FONT, size=13, bold=True, color="1F3864")
    if note:
        ws["A2"] = note
        ws["A2"].font = NOTE_FONT
        ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")


def _header(ws, row, headers):
    for j, h in enumerate(headers, start=1):
        c = ws.cell(row, j, h)
        c.font = Font(name=FONT, bold=True, color="FFFFFF", size=10)
        c.fill = HDR_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = BORDER
    ws.row_dimensions[row].height = 42


def _widths(ws, widths):
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w


def _write_df(ws, df, start_row, formats):
    _header(ws, start_row, list(df.columns))
    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for j, v in enumerate(row, start=1):
            if isinstance(v, pd.Timestamp):
                v = v.to_pydatetime()
            elif hasattr(v, "item"):
                v = v.item()
            c = ws.cell(i, j, v)
            c.font = Font(name=FONT, size=10)
            c.border = BORDER
            fmt = formats.get(df.columns[j - 1])
            if fmt:
                c.number_format = fmt
    return start_row + len(df)


def _ranking_sheet(wb, name, title, note, df, formats, widths):
    ws = wb.create_sheet(name)
    _title(ws, title, note)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(df.columns))
    ws.row_dimensions[2].height = 64
    last = _write_df(ws, df, 4, formats)
    ws.auto_filter.ref = f"A4:{get_column_letter(len(df.columns))}{last}"
    ws.freeze_panes = "A5"
    _widths(ws, widths)
    return ws


def write_analises(path: Path, t51_lit, t51_norm, t52, t53, t54: dict, unit: dict, dissertativa: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Leia-me"
    _title(ws, "Case – Análises de negócio (itens 5.1 a 5.4)")
    linhas = [
        "Fonte: base consolidada gerada na Parte 1 (output/base_consolidada.xlsx). Período: 01/06/2026 a 13/07/2026.",
        "Dados ilustrativos (conforme o case). Detalhes de método e todas as premissas: PREMISSAS.md.",
        "",
        "Abas:",
        "  5.1_Literal / 5.1_Normalizado – 10 maiores concessões de desconto (Total, por Região e por Gestão de Vendas).",
        "  5.2 – 10 maiores recorrências de aprovação em 30 dias (métrica 4.3.1), nos mesmos 3 recortes.",
        "  5.3 – cotações aprovadas por Cliente Condição (% = fórmula).",
        "  5.4 – fretes zerados em CIF por expedição, separando 'frete zero informado' de 'sem informação' (% = fórmula).",
        "  5.4_Aprovadas / 5.4_Incoterm_NI – sensibilidade (só aprovadas) e cotações com Incoterm não informado.",
        "  5.4_Recomendação – resposta dissertativa.",
        "",
        "Leitura rápida das definições:",
        "  Desconto = -(Var. Preço Proposto); cotações Aprovadas; soma líquida (aumentos compensam reduções).",
        "  'Literal' soma o campo como está (mistura R$/saco e R$/t). 'Normalizado' converte saco em R$/t (x 20).",
        f"  Evidência da conversão: preço mediano Tonelada ({unit['mediana_tonelada']:.2f}) / Saco ({unit['mediana_saco']:.2f}) = {unit['razao']:.1f}x (~20 sacos de 50 kg por t).",
        "  Var. Preço Proposto é diferença de PREÇO UNITÁRIO; sem volume na base, não equivale a impacto financeiro total.",
        "  Rankings 5.1/5.2 são valores calculados em Python; totais e percentuais de 5.3/5.4 são fórmulas.",
    ]
    for i, l in enumerate(linhas, start=3):
        ws.cell(i, 1, l).font = Font(name=FONT, size=10, bold=l.endswith(":"))
    ws.column_dimensions["A"].width = 140

    money = "#,##0.00"
    f51 = {"Desconto líquido (R$, soma literal)": money, "Desconto líquido normalizado (R$/t)": money,
           "Desconto bruto (R$, só reduções)": money}
    w51 = [14, 22, 10, 16, 20, 20, 20, 18, 20]
    _ranking_sheet(wb, "5.1_Literal", "5.1 – Maiores concessões de desconto (soma literal de Var. Preço Proposto)",
                   "Ranking pela soma literal (mistura R$/saco e R$/t, como definido no case). Considera cotações Aprovadas com Var informada; "
                   "desconto = -Var (soma líquida). Qtd. solicitações conta todas as cotações do cliente, qualquer status. "
                   "Posição = ranking dentro do Grupo (Total, cada Região, cada Gestão). Desempate: maior Qtd. aprovadas, depois código do cliente.",
                   t51_lit, f51, w51)
    _ranking_sheet(wb, "5.1_Normalizado", "5.1 – Maiores concessões de desconto (normalizado em R$/t)",
                   "Mesmo critério, convertendo Embalagem 'Saco' para R$/t (x 20) antes de somar, para não misturar unidades. "
                   "Premissa de conversão evidenciada na aba Leia-me.",
                   t51_norm, f51, w51)
    f52 = {"Soma variação 30d no pico (R$)": money, "Data do pico": "DD/MM/YYYY"}
    _ranking_sheet(wb, "5.2", "5.2 – Maior recorrência de aprovações na janela de 30 dias (métrica 4.3.1)",
                   "A métrica 4.3.1 é calculada por linha (cliente + material + expedição). Para ranquear clientes usa-se o PICO observado. "
                   "Desempates: maior desconto acumulado na linha do pico (Soma 4.3.2 mais negativa), depois mais cotações elegíveis no período. "
                   "'Empate no corte' = há mais clientes com o mesmo pico do que vagas no top 10 (a posição entre eles é arbitrada pelos desempates).",
                   t52, f52, [14, 22, 10, 16, 16, 18, 14, 12, 12, 16, 12])

    # ---- 5.3 (fórmulas)
    ws = wb.create_sheet("5.3")
    _title(ws, "5.3 – Cotações aprovadas por Cliente Condição",
           "% do total = Qtd. aprovadas da categoria / total de aprovadas. Taxa de aprovação = aprovadas / solicitações (todos os status).")
    ws.merge_cells("A2:E2")
    ws.row_dimensions[2].height = 30
    _header(ws, 4, ["Cliente Condição", "Qtd. cotações aprovadas", "% do total de aprovadas",
                    "Qtd. solicitações (todos os status)", "Taxa de aprovação"])
    n = len(t53)
    for i, r in enumerate(t53.itertuples(index=False), start=5):
        ws.cell(i, 1, r[0]); ws.cell(i, 2, int(r[1])); ws.cell(i, 4, int(r[2]))
        ws.cell(i, 3, f"=B{i}/B${5 + n}").number_format = "0.0%"
        ws.cell(i, 5, f"=IF(D{i}=0,0,B{i}/D{i})").number_format = "0.0%"
    tr = 5 + n
    ws.cell(tr, 1, "Total")
    ws.cell(tr, 2, f"=SUM(B5:B{tr - 1})"); ws.cell(tr, 4, f"=SUM(D5:D{tr - 1})")
    ws.cell(tr, 3, f"=SUM(C5:C{tr - 1})").number_format = "0.0%"
    ws.cell(tr, 5, f"=B{tr}/D{tr}").number_format = "0.0%"
    for i in range(5, tr + 1):
        for j in range(1, 6):
            c = ws.cell(i, j); c.font = Font(name=FONT, size=10, bold=(i == tr)); c.border = BORDER
            if i == tr: c.fill = TOT_FILL
            if j in (2, 4): c.number_format = "#,##0"
    _widths(ws, [20, 18, 18, 22, 16])

    # ---- 5.4 (fórmulas)
    def sheet54(name, title, note, tab, extra_note=None):
        ws = wb.create_sheet(name)
        _title(ws, title, note)
        ws.merge_cells("A2:I2"); ws.row_dimensions[2].height = 58
        heads = ["Expedição", "Total cotações CIF", "Frete = 0 (informado)", "% frete zero informado / total CIF",
                 "Sem informação de frete (sem correspondência SalesForce)", "% sem informação / total CIF",
                 "Frete informado (diferente de 0)", "Conferência (deve ser 0)", "Leitura"]
        _header(ws, 4, heads)
        m = len(tab)
        for i, r in enumerate(tab.itertuples(index=False), start=5):
            ws.cell(i, 1, r[0]); ws.cell(i, 2, int(r[1])); ws.cell(i, 3, int(r[2]))
            ws.cell(i, 5, int(r[3])); ws.cell(i, 7, int(r[4]))
            ws.cell(i, 4, f"=IF(B{i}=0,0,C{i}/B{i})").number_format = "0.0%"
            ws.cell(i, 6, f"=IF(B{i}=0,0,E{i}/B{i})").number_format = "0.0%"
            ws.cell(i, 8, f"=B{i}-C{i}-E{i}-G{i}")
            ws.cell(i, 9, f'=IF(E{i}>0,"Contém casos sem informação",IF(C{i}>0,"Frete zero informado","Sem zeros"))')
        tr = 5 + m
        ws.cell(tr, 1, "Total")
        for col in "BCEGH":
            ws[f"{col}{tr}"] = f"=SUM({col}5:{col}{tr - 1})"
        ws.cell(tr, 4, f"=C{tr}/B{tr}").number_format = "0.0%"
        ws.cell(tr, 6, f"=E{tr}/B{tr}").number_format = "0.0%"
        for i in range(5, tr + 1):
            for j in range(1, 10):
                c = ws.cell(i, j); c.font = Font(name=FONT, size=10, bold=(i == tr)); c.border = BORDER
                if i == tr: c.fill = TOT_FILL
                if j in (2, 3, 5, 7, 8): c.number_format = "#,##0"
        ws.freeze_panes = "B5"
        _widths(ws, [12, 14, 16, 18, 26, 18, 18, 14, 30])
        return ws

    sheet54("5.4", "5.4 – Fretes zerados em operações CIF, por expedição",
            "Universo: cotações com Incoterm = CIF, todos os status (denominador = total CIF da própria expedição). "
            "'Frete = 0 (informado)': existe registro no SalesForce com frete 0. 'Sem informação': a cotação não tem correspondência no SalesForce "
            "(frete vazio, nunca assumido como 0).", t54["cif_todas"])
    sheet54("5.4_Aprovadas", "5.4 (sensibilidade) – somente cotações CIF aprovadas",
            "Mesma estrutura, restrita a Status da Cotação = Aprovada (o frete zero aprovado é o que já afetou preço).", t54["cif_aprovadas"])

    ws = wb.create_sheet("5.4_Incoterm_NI")
    _title(ws, "5.4 (complemento) – cotações com Incoterm 'Sem informação do Sales Force'",
           "Não entram na tabela CIF porque o Incoterm é desconhecido, mas podem esconder operações CIF sem frete. "
           "Todas as 89 sem correspondência no SalesForce estão aqui (mais 149 com frete 0 informado).")
    ws.merge_cells("A2:D2"); ws.row_dimensions[2].height = 44
    last = _write_df(ws, t54["incoterm_desconhecido"], 4, {})
    _widths(ws, [14, 24, 24, 22])
    r0 = last + 3
    ws.cell(r0, 1, "Cotação CIF sem correspondência no SalesForce:").font = Font(name=FONT, bold=True)
    c = t54["casos_sem_info"].copy()
    c["Dt. Criação Sol."] = pd.to_datetime(c["Dt. Criação Sol."])
    _write_df(ws, c, r0 + 1, {"Dt. Criação Sol.": "DD/MM/YYYY"})
    ws.column_dimensions["E"].width = 14; ws.column_dimensions["F"].width = 14; ws.column_dimensions["G"].width = 14

    ws = wb.create_sheet("5.4_Recomendação")
    _title(ws, "5.4 – Recomendação para os casos sem informação de frete")
    ws["A3"] = dissertativa
    ws["A3"].alignment = Alignment(wrap_text=True, vertical="top")
    ws["A3"].font = Font(name=FONT, size=11)
    ws.column_dimensions["A"].width = 130
    ws.row_dimensions[3].height = 330

    wb.save(path)
