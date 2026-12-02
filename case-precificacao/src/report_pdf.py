"""Gráficos (matplotlib) e relatório em PDF (reportlab) com resultados 5.1-5.4 e discussão."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from . import config as C

NAVY, ORANGE, GREY = "#1F3864", "#C55A11", "#8EA9DB"


def br(x, nd=2):
    s = f"{x:,.{nd}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def ms(x):
    """Milhares com ponto (pt-BR)."""
    return f"{int(x):,}".replace(",", ".")


def pct(x, nd=1):
    return br(100 * x, nd) + "%"


# ------------------------------------------------------------------ gráficos
def make_charts(df, t51l, t51n, t52, t53, t54, gdir: Path) -> dict[str, Path]:
    gdir.mkdir(parents=True, exist_ok=True)
    out = {}
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

    # 5.1
    a = t51l[t51l.Recorte == "Total"].copy(); b = t51n[t51n.Recorte == "Total"].copy()
    both = set(a["Código do Cliente"]) & set(b["Código do Cliente"])
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2))
    for axx, tab, col, ttl in ((ax[0], a, "Desconto líquido (R$, soma literal)", "Soma literal (R$ e R$/t misturados)"),
                               (ax[1], b, "Desconto líquido normalizado (R$/t)", "Normalizado (R$/t)")):
        t = tab.iloc[::-1]
        cores = [NAVY if c in both else GREY for c in t["Código do Cliente"]]
        axx.barh(t["Código do Cliente"], t[col], color=cores)
        for y, v in enumerate(t[col]):
            axx.text(v, y, " " + br(v, 0), va="center", fontsize=8)
        axx.set_title(ttl, fontsize=10, color=NAVY)
        axx.set_xlim(0, t[col].max() * 1.15)
    fig.suptitle("5.1 – Top 10 clientes por concessão de desconto (escuro = aparece nos dois rankings)", fontsize=10)
    fig.tight_layout(); p = gdir / "g51.png"; fig.savefig(p, dpi=170); plt.close(fig); out["g51"] = p

    # 5.2
    pk = df.groupby(C.COL_CLIENTE)[C.NEW_QTD_30D].max()
    vc = pk[pk >= 1].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.bar(vc.index.astype(str), vc.values, color=NAVY)
    for x, v in zip(vc.index.astype(str), vc.values):
        ax.text(x, v, str(v), ha="center", va="bottom", fontsize=8)
    ax.set_xlabel("Pico de cotações aprovadas em 30 dias (métrica 4.3.1)"); ax.set_ylabel("Nº de clientes")
    ax.set_title(f"5.2 – Clientes com recorrência (pico >= 1): {int(vc.sum())} de {len(pk)}", fontsize=10, color=NAVY)
    fig.tight_layout(); p = gdir / "g52.png"; fig.savefig(p, dpi=170); plt.close(fig); out["g52"] = p

    # 5.3
    fig, ax = plt.subplots(figsize=(6, 3.2))
    tot = t53.iloc[:, 1].sum()
    ax.bar(t53["Cliente Condição"], t53.iloc[:, 1], color=NAVY)
    for x, v in zip(t53["Cliente Condição"], t53.iloc[:, 1]):
        ax.text(x, v, f"{v}\n({pct(v / tot)})", ha="center", va="bottom", fontsize=8)
    ax.set_ylim(0, t53.iloc[:, 1].max() * 1.2); ax.set_ylabel("Cotações aprovadas")
    ax.set_title("5.3 – Cotações aprovadas por Cliente Condição", fontsize=10, color=NAVY)
    fig.tight_layout(); p = gdir / "g53.png"; fig.savefig(p, dpi=170); plt.close(fig); out["g53"] = p

    # 5.4
    t = t54["cif_todas"]
    z = t[(t.iloc[:, 2] > 0) | (t.iloc[:, 3] > 0)].copy()
    z["pz"] = z.iloc[:, 2] / z.iloc[:, 1]; z["ps"] = z.iloc[:, 3] / z.iloc[:, 1]
    z = z.sort_values("pz", ascending=True)
    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.barh(z["Expedição"], 100 * z["pz"], color=ORANGE, label="Frete = 0 (informado)")
    ax.barh(z["Expedição"], 100 * z["ps"], left=100 * z["pz"], color="#7F7F7F", label="Sem informação (sem correspondência)")
    for y, (_, r) in enumerate(z.iterrows()):
        ax.text(100 * (r.pz + r.ps), y, f"  {int(r.iloc[2] + r.iloc[3])}/{int(r.iloc[1])}", va="center", fontsize=8)
    ax.set_xlabel("% das cotações CIF da expedição"); ax.legend(frameon=False, loc="lower right")
    ax.set_title("5.4 – Frete zerado ou ausente em CIF (expedições com ocorrência; rótulo = casos/total CIF)", fontsize=9, color=NAVY)
    ax.set_xlim(0, 100 * (z.pz + z.ps).max() * 1.2)
    fig.tight_layout(); p = gdir / "g54.png"; fig.savefig(p, dpi=170); plt.close(fig); out["g54"] = p
    return out


# ------------------------------------------------------------------ PDF
def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=17, textColor=colors.HexColor(NAVY), spaceAfter=4),
        "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=13, textColor=colors.HexColor(NAVY), spaceBefore=10, spaceAfter=4),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, textColor=colors.HexColor(ORANGE), spaceBefore=8, spaceAfter=3),
        "p": ParagraphStyle("p", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.2, leading=12.4, alignment=TA_JUSTIFY, spaceAfter=4),
        "b": ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.2, leading=12.4, leftIndent=10, bulletIndent=0, spaceAfter=2),
        "note": ParagraphStyle("n", parent=ss["BodyText"], fontName="Helvetica-Oblique", fontSize=7.8, leading=10, textColor=colors.HexColor("#595959")),
        "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=7.6, leading=9),
        "cellh": ParagraphStyle("ch", fontName="Helvetica-Bold", fontSize=7.4, leading=9, textColor=colors.white),
    }


def _table(df, st, widths=None, fmts=None, font=7.6, total_row=False):
    fmts = fmts or {}
    data = [[Paragraph(str(c).replace("&", "&amp;"), st["cellh"]) for c in df.columns]]
    for r in df.itertuples(index=False):
        row = []
        for c, v in zip(df.columns, r):
            if c in fmts: txt = fmts[c](v)
            elif isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)): txt = ms(v)
            elif isinstance(v, (float, np.floating)): txt = br(v)
            elif isinstance(v, pd.Timestamp): txt = v.strftime("%d/%m/%Y")
            elif isinstance(v, (bool, np.bool_)): txt = "sim" if v else ""
            else: txt = str(v)
            row.append(Paragraph(txt.replace("&", "&amp;"), st["cell"]))
        data.append(row)
    W = 515
    widths = widths or [W / len(df.columns)] * len(df.columns)
    t = Table(data, colWidths=widths, repeatRows=1)
    sty = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#BFBFBF")),
           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F2F2")])]
    if total_row:
        sty += [("BACKGROUND", (0, len(data) - 1), (-1, len(data) - 1), colors.HexColor("#D9E1F2"))]
    t.setStyle(TableStyle(sty))
    return t


def _footer(canvas, doc):
    canvas.saveState(); canvas.setFont("Helvetica", 7.5); canvas.setFillColor(colors.HexColor("#7F7F7F"))
    canvas.drawString(40, 22, "Case Cientista de Dados e Performance – dados ilustrativos")
    canvas.drawRightString(A4[0] - 40, 22, f"Página {doc.page}")
    canvas.restoreState()


def facts(df, t51l, t51n, t52, t53, t54, stats, unit):
    f = {}
    ap = df[df["_aprovada"] & df[C.COL_VAR].notna()]
    d = -ap[C.COL_VAR]
    by = d.groupby(ap[C.COL_CLIENTE]).sum().sort_values(ascending=False)
    f["n_cli_desc"] = len(by); f["share_top10"] = by.head(10).sum() / by.sum(); f["tot_lit"] = by.sum()
    a = t51l[t51l.Recorte == "Total"]; b = t51n[t51n.Recorte == "Total"]
    f["overlap"] = len(set(a["Código do Cliente"]) & set(b["Código do Cliente"]))
    f["um_unico"] = int((a["Qtd. cotações aprovadas c/ desconto"] == 1).sum())
    f["top1_lit"] = a.iloc[0]; f["top1_norm"] = b.iloc[0]
    pk = df.groupby(C.COL_CLIENTE)[C.NEW_QTD_30D].max()
    f["n_cli"] = len(pk); f["pk1"] = int((pk >= 1).sum()); f["pk2"] = int((pk >= 2).sum()); f["pk3"] = int((pk >= 3).sum())
    t = t52[t52.Recorte == "Total"]
    f["mat1341"] = int((t["Material (pico)"].astype(str) == "1341").sum())
    f["inc_rows"] = int(df["flag_janela_incompleta"].sum()) if "flag_janela_incompleta" in df else stats["janela_incompleta_linhas"]
    cond = t53.set_index("Cliente Condição"); tot = cond.iloc[:, 0].sum()
    f["cond_pct"] = (cond.iloc[:, 0] / tot).to_dict(); f["cond_taxa"] = (cond.iloc[:, 0] / cond.iloc[:, 1]).to_dict()
    m = ap.groupby("Cliente Condição")[C.COL_VAR].mean(); f["cond_var"] = m.to_dict()
    c = t54["cif_todas"]; f["cif_n"] = int(c.iloc[:, 1].sum()); f["cif_z"] = int(c.iloc[:, 2].sum()); f["cif_s"] = int(c.iloc[:, 3].sum())
    f["exp_z"] = int((c.iloc[:, 2] > 0).sum()); f["exp_n"] = len(c)
    ca = t54["cif_aprovadas"]; f["cifa_n"] = int(ca.iloc[:, 1].sum()); f["cifa_z"] = int(ca.iloc[:, 2].sum())
    r = c.set_index("Expedição"); ra = ca.set_index("Expedição")
    f["b101"] = (int(r.loc["B101"].iloc[0]), int(r.loc["B101"].iloc[1])); f["b101a"] = (int(ra.loc["B101"].iloc[0]), int(ra.loc["B101"].iloc[1]))  # (total, zeros)
    f["top_z"] = c.head(5)["Expedição"].tolist()
    inc = t54["incoterm_desconhecido"]; f["ni_n"] = int(inc.iloc[:, 1].sum()); f["ni_s"] = int(inc.iloc[:, 2].sum())
    f["ni_top"] = inc.head(2)["Expedição"].tolist()
    return f


def dissertativa(f) -> str:
    return (
        f"Os casos sem informação de frete são {f['cif_s'] + f['ni_s']} cotações sem correspondência no SalesForce: {f['cif_s']} é CIF "
        f"(aprovada, expedição B237) e {f['ni_s']} têm também o Incoterm desconhecido. Não devem ser tratados como frete zero, nem completados "
        "com um valor médio sem sinalização. Em CIF o frete compõe o preço: sem ele não se sabe se o desconto aprovado preserva a margem, "
        "e o risco é conceder desconto sobre um preço líquido incorreto, difícil de corrigir depois da aprovação. "
        f"Há ainda {f['cif_z']} cotações CIF ({pct(f['cif_z'] / f['cif_n'])}) com frete zero informado, concentradas em {f['exp_z']} de {f['exp_n']} expedições "
        f"(na B101, {pct(f['b101'][1] / f['b101'][0], 0)} das CIF e {pct(f['b101a'][1] / f['b101a'][0], 0)} das aprovadas). "
        "Esse padrão sugere tabela de frete não parametrizada, e não frete grátis. "
        "Ação prática: (1) separar três grupos (sem registro, zero informado, frete válido) e tratá-los em filas distintas; "
        "(2) priorizar as aprovadas, começando pelas expedições com mais ocorrências (B101, B117, B118, B115, B116), e pedir à Logística e ao Comercial "
        "a confirmação do frete e do Incoterm; (3) até a confirmação, precificar com estimativa (mediana de frete por expedição e material) "
        "marcada como estimada, nunca com 0; (4) tornar Frete Comercial e Incoterm obrigatórios no fluxo da cotação e gerar um alerta diário "
        "de CIF com frete zero ou ausente antes da aprovação; (5) revisar as cotações já aprovadas afetadas, após receber o dado."
    )


def build_pdf(path: Path, df, tabs: dict, charts: dict, stats: dict, unit: dict) -> None:
    st = _styles()
    t51l, t51n, t52, t53, t54 = tabs["t51l"], tabs["t51n"], tabs["t52"], tabs["t53"], tabs["t54"]
    f = facts(df, t51l, t51n, t52, t53, t54, stats, unit)
    S = []
    P = lambda txt, k="p": S.append(Paragraph(txt, st[k]))
    BL = lambda txt: S.append(Paragraph(txt, st["b"], bulletText="•"))

    P("Case Técnico – Cientista de Dados e Performance", "title")
    P(f"Análises e discussão dos resultados – base de {stats['periodo'][0][8:]}/{stats['periodo'][0][5:7]}/2026 a "
      f"{stats['periodo'][1][8:]}/{stats['periodo'][1][5:7]}/2026 ({ms(stats['cot_linhas'])} cotações).", "note")

    P("Resumo executivo", "h1")
    t1 = f["top1_lit"]
    BL(f"<b>Concessões (5.1):</b> o ranking pela soma literal do campo é dominado por poucas cotações em tonelada; {f['um_unico']} dos 10 clientes do topo têm uma única "
       f"cotação aprovada. Normalizando para R$/t, só {f['overlap']} dos 10 permanecem. Os 10 maiores respondem por {pct(f['share_top10'])} do desconto líquido literal entre {ms(f['n_cli_desc'])} clientes.")
    BL(f"<b>Recorrência (5.2):</b> apenas {f['pk1']} de {ms(f['n_cli'])} clientes ({pct(f['pk1'] / f['n_cli'])}) têm pelo menos 1 aprovação prévia na janela de 30 dias no mesmo cliente-material-expedição; "
       f"{f['pk3']} chegam a 3 ou mais. O topo (6 aprovações) é formado por 3 clientes.")
    BL(f"<b>Perfil (5.3):</b> Cresce ({pct(f['cond_pct']['Cresce'])}) e Churn ({pct(f['cond_pct']['Churn'])}) concentram {pct(f['cond_pct']['Cresce'] + f['cond_pct']['Churn'], 0)} das aprovações; "
       f"Novo tem a menor taxa de aprovação ({pct(f['cond_taxa']['Novo'])}) e o maior desconto médio.")
    BL(f"<b>Frete em CIF (5.4):</b> {f['cif_z']} de {ms(f['cif_n'])} cotações CIF ({pct(f['cif_z'] / f['cif_n'])}) têm frete zero informado, concentradas em {f['exp_z']} de {f['exp_n']} expedições (B101: {pct(f['b101'][1] / f['b101'][0], 0)}); "
       f"apenas {f['cif_s']} CIF não tem informação de frete. O risco maior está nas {f['ni_n']} cotações com Incoterm desconhecido.")
    BL("<b>Limite estrutural:</b> 'Var. Preço Proposto' é diferença de preço unitário (R$/saco ou R$/t) e a base não traz volume; os valores medem intensidade de desconto, não impacto financeiro.")

    # --- Parte 1
    P("1. Tratamento dos dados (Parte 1)", "h1")
    rows = pd.DataFrame([
        ["Cotações lidas / cabeçalho", f"{ms(stats['cot_linhas'])} linhas; cabeçalho detectado por código (linha 3)"],
        ["SalesForce: linhas lidas", f"{ms(stats['sf_linhas_lidas'])} (arquivo vai até o limite do Excel)"],
        ["SalesForce: linhas descartadas", f"{ms(stats['sf_linhas_em_branco_descartadas'])} em branco (vinham com Frete/Chapa = 0) + {stats['sf_linhas_chave_incompleta_descartadas']} com chave incompleta"],
        ["SalesForce: linhas válidas", f"{ms(stats['sf_linhas_validas'])}"],
        ["Duplicatas exatas removidas", str(stats["sf_duplicatas_exatas_removidas"])],
        ["Chaves com valores divergentes", f"{stats['sf_chaves_divergentes_resolvidas']} – mantida a linha de maior |Frete| (Chapa da mesma linha)"],
        ["Cotações com correspondência", f"{ms(stats['cot_com_correspondencia'])} de {ms(stats['cot_linhas'])}; sem correspondência: {stats['cot_sem_correspondencia']} (Frete e Chapa vazios)"],
        ["Linhas da base após o cruzamento", f"{ms(stats['cot_linhas'])} (validado: não cresceu)"],
        ["Janela de 30 dias", f"[d-30, d) por cliente+material+expedição; {ms(stats['janela_incompleta_linhas'])} linhas com histórico incompleto (início da base); validada contra implementação ingênua"],
    ], columns=["Etapa", "Resultado"])
    S.append(_table(rows, st, [150, 365]))
    P("Todas as decisões diante de ambiguidade estão em PREMISSAS.md.", "note")

    # --- 5.1
    P("2. Resultados e discussão", "h1")
    P("5.1 Maiores concessões de desconto", "h2")
    c51 = {"Desconto líquido (R$, soma literal)": br, "Desconto líquido normalizado (R$/t)": br, "Desconto bruto (R$, só reduções)": br}
    cols = ["Posição", "Código do Cliente", "Desconto líquido (R$, soma literal)", "Desconto líquido normalizado (R$/t)",
            "Qtd. cotações aprovadas c/ desconto", "Qtd. solicitações (todos os status)"]
    S.append(KeepTogether([Paragraph("<b>Total – soma literal do campo (como definido no case)</b>", st["p"]),
                           _table(t51l[t51l.Recorte == "Total"][cols], st, [48, 86, 108, 108, 80, 85], c51)]))
    S.append(Spacer(1, 4))
    S.append(KeepTogether([Paragraph("<b>Total – normalizado em R$/t (saco x 20)</b>", st["p"]),
                           _table(t51n[t51n.Recorte == "Total"][cols], st, [48, 86, 108, 108, 80, 85], c51)]))
    S.append(Spacer(1, 4)); S.append(Image(str(charts["g51"]), width=500, height=210))
    P(f"<b>Leitura.</b> A soma literal mistura R$/saco e R$/t: a mediana de preço da tonelada é {br(unit['razao'], 1)}x a do saco, coerente com ~20 sacos por tonelada. "
      f"Por isso o ranking literal favorece poucas cotações em tonelada (cliente {t1['Código do Cliente']}: R$ {br(t1['Desconto líquido (R$, soma literal)'])}), "
      f"enquanto o normalizado sobe clientes de saco com muitas cotações (como {f['top1_norm']['Código do Cliente']}, R$ {br(f['top1_norm']['Desconto líquido normalizado (R$/t)'], 0)}/t com {int(f['top1_norm']['Qtd. cotações aprovadas c/ desconto'])} cotações). "
      f"Só {f['overlap']} clientes aparecem nos dois rankings; recomenda-se usar o normalizado para decisões comerciais e o literal apenas como reconciliação com a definição do case. "
      "No top 10 total, desconto líquido e bruto coincidem (não há aumentos aprovados entre os 10), logo o tratamento de sinal não altera o ranking. "
      "A concentração é moderada: o top 10 responde por cerca de um quarto do desconto líquido literal, sem dominância de um único cliente.")
    P("Recortes por Região e por Gestão de Vendas (top 10 em cada grupo) estão no Anexo A e nas abas 5.1_Literal e 5.1_Normalizado. "
      "Nenhum cliente aparece em mais de uma Região; 4 aparecem em mais de uma Gestão e são ranqueados em cada uma.", "note")

    # --- 5.2
    P("5.2 Recorrência de aprovações (métrica 4.3.1)", "h2")
    c52 = {"Soma variação 30d no pico (R$)": br}
    cols2 = ["Posição", "Código do Cliente", "Qtd. aprovadas 30d (pico)", "Soma variação 30d no pico (R$)", "Data do pico",
             "Material (pico)", "Expedição (pico)", "Cotações elegíveis no período", "Empate no corte"]
    S.append(_table(t52[t52.Recorte == "Total"][cols2], st, [42, 64, 56, 68, 54, 46, 50, 70, 65], c52))
    S.append(Spacer(1, 4)); S.append(Image(str(charts["g52"]), width=330, height=176))
    P(f"<b>Leitura.</b> Como a métrica é calculada por linha (cliente+material+expedição), ranqueou-se cada cliente pelo seu <b>pico</b>. "
      f"A recorrência é rara: {f['pk1']} clientes têm ao menos 1 aprovação prévia na janela, {f['pk2']} têm 2 ou mais e {f['pk3']} têm 3 ou mais. "
      f"Há 3 clientes com pico 6 (101078283, 101021141, 101081797). Do 8º ao 16º lugar há 9 clientes empatados com pico 3 disputando 3 vagas; o desempate (maior desconto acumulado no pico) está sinalizado na coluna 'Empate no corte'. "
      f"{f['mat1341']} dos 10 picos são do material 1341, o que sugere que a repetição de aprovações se concentra em poucos produtos e expedições (B229, B115). "
      f"O cliente 101080193 tem poucas aprovações, mas soma -420,07 no pico (cotação de tonelada), então o desempate pelo valor muda sua posição. "
      f"<b>Cautela:</b> a base tem 43 dias; {ms(f['inc_rows'])} das {ms(stats['cot_linhas'])} linhas têm menos de 30 dias de histórico, logo a métrica é um piso e tende a crescer com mais histórico.")
    P("Recortes por Região e Gestão: Anexo A e aba 5.2. Em grupos pequenos (Norte, Zona Leste) quase todos os clientes têm pico 0 ou 1, e a posição reflete apenas os desempates.", "note")

    # --- 5.3
    P("5.3 Perfil de cliente (cotações aprovadas por Cliente Condição)", "h2")
    t = t53.copy(); tot = t.iloc[:, 1].sum()
    t["% do total de aprovadas"] = t.iloc[:, 1] / tot; t["Taxa de aprovação"] = t.iloc[:, 1] / t.iloc[:, 2]
    t.loc[len(t)] = ["Total", tot, t.iloc[:, 2].sum(), 1.0, tot / t.iloc[:, 2].sum()]
    S.append(_table(t, st, [100, 100, 120, 100, 95], {"% do total de aprovadas": lambda v: pct(v), "Taxa de aprovação": lambda v: pct(v),
                                                      "Qtd. cotações aprovadas": lambda v: f"{ms(int(v))}",
                                                      "Qtd. solicitações (todos os status)": lambda v: f"{ms(int(v))}"}, total_row=True))
    S.append(Spacer(1, 4)); S.append(Image(str(charts["g53"]), width=330, height=176))
    P(f"<b>Leitura.</b> Cresce ({pct(f['cond_pct']['Cresce'])}) e Churn ({pct(f['cond_pct']['Churn'])}) somam {pct(f['cond_pct']['Cresce'] + f['cond_pct']['Churn'], 0)} das aprovações. "
      f"Um terço das aprovações é de clientes Churn, o que pode ser tentativa de retenção ou perda de volume; a base não permite avaliar a efetividade, vale cruzar com a evolução de compra. "
      f"Novo é o perfil com maior desconto médio e menor aprovação: taxa de aprovação de {pct(f['cond_taxa']['Novo'])} (a menor) e Var média aprovada de {br(f['cond_var']['Novo'])} contra {br(f['cond_var']['Churn'])} em Churn "
      "(médias dos valores literais, mistura de unidades). 'Igual' tem 1 registro e deve ser lido como ruído. Nenhuma cotação aprovada ficou sem categoria.")

    # --- 5.4
    h54 = Paragraph("5.4 Fretes zerados em operações CIF", st["h2"])
    c = t54["cif_todas"].copy()
    c["% frete zero / total CIF"] = c.iloc[:, 2] / c.iloc[:, 1]; c["% sem informação / total CIF"] = c.iloc[:, 3] / c.iloc[:, 1]
    resumo = c[(c.iloc[:, 2] > 0) | (c.iloc[:, 3] > 0)].copy()
    tot = pd.DataFrame([["Total CIF (todas as expedições)", c.iloc[:, 1].sum(), c.iloc[:, 2].sum(), c.iloc[:, 3].sum(), c.iloc[:, 4].sum(),
                         c.iloc[:, 2].sum() / c.iloc[:, 1].sum(), c.iloc[:, 3].sum() / c.iloc[:, 1].sum()]], columns=resumo.columns)
    resumo = pd.concat([resumo, tot], ignore_index=True)
    resumo.columns = ["Expedição", "Total CIF", "Frete = 0 (informado)", "Sem informação", "Frete informado (diferente de 0)",
                      "% frete zero / total CIF", "% sem informação / total CIF"]
    S.append(KeepTogether([h54, Paragraph(f"Expedições com alguma ocorrência ({f['exp_z'] + (1 if f['cif_s'] else 0)} de {f['exp_n']}); as demais não têm frete zero nem ausente (tabela completa na aba 5.4).", st["note"]),
                           _table(resumo, st, [95, 55, 70, 62, 80, 78, 75], {"% frete zero / total CIF": pct, "% sem informação / total CIF": pct}, total_row=True)]))
    S.append(Spacer(1, 4)); S.append(Image(str(charts["g54"]), width=420, height=224))
    P(f"<b>Leitura.</b> A distinção pedida resulta em {f['cif_z']} cotações com frete efetivamente zero e {f['cif_s']} sem informação (B237, aprovada). Esse caso tem registro no SalesForce com o mesmo ID SAP e material, porém com a expedição B118 (frete -105,90): pode ser divergência de cadastro e deve ser verificado antes de qualquer imputação. "
      f"Os zeros não são aleatórios: ocorrem em {f['exp_z']} das {f['exp_n']} expedições e todas as demais têm zero casos. Todos são Banda ou PrecoFixo, portanto não decorrem de tipos em que o frete não se aplica. "
      f"A B101 é a mais crítica ({f['b101'][1]} de {f['b101'][0]} CIF, {pct(f['b101'][1] / f['b101'][0], 0)}; entre as aprovadas, {f['b101a'][1]} de {f['b101a'][0]}, {pct(f['b101a'][1] / f['b101a'][0], 0)}). "
      f"Restringindo a aprovadas, são {f['cifa_z']} de {ms(f['cifa_n'])} ({pct(f['cifa_z'] / f['cifa_n'])}), ou seja, já há frete zero em cotações aprovadas." + " "
      f"<b>Alerta:</b> {f['ni_n']} cotações têm Incoterm 'Sem informação do Sales Force' e ficam fora da conta CIF; {f['ni_s']} delas nem têm registro de frete (concentradas em {', '.join(f['ni_top'])}). "
      "Se parte delas for CIF, a subnotificação real é maior do que a tabela mostra.")
    P("Resposta dissertativa – recomendação para os casos sem informação de frete", "h2")
    P(dissertativa(f))

    # --- limitações
    lim_head = Paragraph("3. Limitações e próximos passos", st["h1"])
    lim = []
    for txt in ("Base de 43 dias: tendências e recorrência são provisórias; a janela de 30 dias é incompleta para 65% das linhas.",
                "Sem volume na base: 'desconto' é intensidade por unidade, não R$ concedidos. Com volume, 5.1 passa a medir impacto financeiro.",
                "A conversão saco -> tonelada (x 20) é inferência por preços; confirmar com o cadastro de materiais.",
                "As 88 cotações sem TipoCotação ficam fora das janelas do 4.3 (regra literal); elas coincidem com as sem correspondência no SalesForce e vale corrigir na origem.",
                "Dados ilustrativos (conforme o case): conclusões de negócio são ilustrativas, o método é o que deve ser reaproveitado."):
        lim.append(Paragraph(txt, st["b"], bulletText="•"))
    S.append(KeepTogether([lim_head] + lim))

    # --- anexo
    S.append(PageBreak())
    P("Anexo A – Recortes por Região e Gestão de Vendas (top 10 em cada grupo)", "h1")
    def anexo(titulo, tab, cols, fm, widths):
        P(titulo, "h2")
        for rec in ("Região", "Gestão de Vendas"):
            sub = tab[tab.Recorte == rec][["Grupo"] + cols]
            sub = sub.rename(columns={"Grupo": rec})
            S.append(_table(sub, st, widths, fm)); S.append(Spacer(1, 6))
    anexo("A.1 – 5.1 soma literal", t51l, ["Posição", "Código do Cliente", "Desconto líquido (R$, soma literal)",
          "Desconto líquido normalizado (R$/t)", "Qtd. cotações aprovadas c/ desconto", "Qtd. solicitações (todos os status)"],
          c51, [84, 42, 70, 90, 88, 70, 71])
    anexo("A.2 – 5.1 normalizado (R$/t)", t51n, ["Posição", "Código do Cliente", "Desconto líquido (R$, soma literal)",
          "Desconto líquido normalizado (R$/t)", "Qtd. cotações aprovadas c/ desconto", "Qtd. solicitações (todos os status)"],
          c51, [84, 42, 70, 90, 88, 70, 71])
    anexo("A.3 – 5.2 recorrência em 30 dias", t52, ["Posição", "Código do Cliente", "Qtd. aprovadas 30d (pico)", "Soma variação 30d no pico (R$)",
          "Material (pico)", "Expedição (pico)", "Empate no corte"], c52, [84, 40, 62, 62, 70, 55, 55, 87])

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=40,
                            title="Case Cientista de Dados e Performance – Análises", author="Candidato")
    doc.build(S, onFirstPage=_footer, onLaterPages=_footer)
    return f
