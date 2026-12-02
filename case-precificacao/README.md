# Case Técnico – Cientista de Dados e Performance

Consolida as bases **COTAÇÕES** (SAP) e **SalesForce**, calcula os indicadores de recorrência em janela de 30 dias
e responde às perguntas de negócio (itens 5.1 a 5.4). Parte 1 é 100% Python, como exigido.

## Estrutura

```
main.py                 ponto de entrada (Parte 1 + Parte 2)
src/
  config.py             nomes de colunas, regras e parâmetros (um único lugar para ajustar premissas)
  load.py               leitura, detecção do cabeçalho, padronização de chaves/tipos
  merge.py              deduplicação do SalesForce e cruzamento (itens 4.1 e 4.2)
  window.py             janela móvel de 30 dias (itens 4.3.1 e 4.3.2)
  export.py             base consolidada .xlsx (item 4.4)
  pipeline.py           orquestra a Parte 1 e grava o log de tratamento
  analysis.py           tabelas dos itens 5.1 a 5.4
  analysis_excel.py     Excel de análises (5.3 e 5.4 com fórmulas)
  report_pdf.py         gráficos + relatório PDF com a discussão
tests/                  testes da janela (caso construído à mão) e da deduplicação
data/                   colocar aqui os dois .xlsx de entrada (não versionados)
output/                 resultados gerados
PREMISSAS.md            lista completa de premissas e decisões
```

## Como executar

```bash
pip install -r requirements.txt
# coloque "COTAÇÕES - CASE.xlsx" e "SalesForce - CASE.xlsx" em data/
python main.py                      # Parte 1 + Parte 2
python main.py --only-part1         # só a base consolidada
python main.py --cotacoes <arq> --salesforce <arq> --out <pasta>   # caminhos explícitos
python -m pytest tests -q           # testes
```

O arquivo do SalesForce tem 1.048.575 linhas (limite do Excel, quase todas em branco); a leitura leva cerca de 1 minuto.
A validação da janela contra uma implementação ingênua O(n²) roda por padrão (`--skip-validation` a desativa).

## Saídas (`output/`)

| Arquivo | Conteúdo |
|---|---|
| `base_consolidada.xlsx` | Aba **Base consolidada** (colunas originais + `Frete Comercial`, `Chapa`, `Qtd. cotações aprovadas 30d`, `Soma da variação de desconto 30d`), aba **Auditoria** (status do frete, flags) e **Dicionário** |
| `analises_5_1_a_5_4.xlsx` | Respostas dos itens 5.1 a 5.4 e a recomendação dissertativa |
| `relatorio_analises.pdf` | Resultados, gráficos, discussão e anexo com os recortes por Região/Gestão |
| `log_tratamento.json` | Contagens de cada etapa de limpeza (reprodutibilidade) |
| `graficos/` | PNGs usados no relatório |

## Bibliotecas

`pandas`, `numpy`, `openpyxl` (Parte 1); `matplotlib` e `reportlab` (gráficos e PDF da Parte 2); `pytest` (testes).

## Principais premissas (resumo; lista completa em PREMISSAS.md)

- **Chave**: ID da Cotação do SAP + Material + Cód. Expedição, padronizada como texto. `left join` com `validate="m:1"` e `assert` de que o nº de linhas não cresce.
- **Deduplicação do SalesForce**: duplicatas exatas removidas; chaves com valores divergentes mantêm a linha de maior |Frete| (Chapa da mesma linha).
- **Sem correspondência**: Frete e Chapa ficam vazios (nunca 0); o status fica na aba Auditoria.
- **Janela**: `[d-30, d)` sobre `Dt. Criação Sol.`, por Cliente+Material+Expedição, só aprovadas Banda/PrecoFixo; 0 quando não há elegíveis; sem extrapolar o início da base.
- **Desconto** = -(Var. Preço Proposto), cotações aprovadas, soma líquida; visão literal e normalizada em R$/t (saco x 20).
