# Premissas e decisões

Toda decisão tomada diante de ambiguidade ou dado inconsistente, com a justificativa e o impacto. Os números vêm de
`output/log_tratamento.json` e da exploração dos dados reais.

## A. Carga e padronização

| # | Decisão | Justificativa / impacto |
|---|---|---|
| A1 | O cabeçalho de COTAÇÕES é localizado por código, procurando a linha que contém `ID da Cotação do SAP` (linha 3). | As linhas 1–2 trazem o aviso de dados ilustrativos e a data 14/07/2026. Fixar a linha tornaria o código frágil. |
| A2 | Chaves lidas como **texto**: sem espaços, sem sufixo `.0`; ID SAP com 10 dígitos (zeros à esquerda); Cód. Expedição em maiúsculas. | Evita "sem correspondência" falsa por tipo (int x str) ou zero à esquerda. As colunas originais são exportadas sem alteração; a padronização usa colunas internas. |
| A3 | `Dt. Criação Sol.` (texto `dd/mm/aaaa`) convertida com formato explícito para data, sem hora. Aceita também datetime nativo do Excel. | Sem formato explícito, `01/06` pode ser lido como mês 01 (ambiguidade dia/mês). Período: 01/06/2026 a 13/07/2026. |
| A4 | `Última Ação em` **não é usada** em nenhum cálculo, só preservada na base. | Regra do case (Tabela 2). |
| A5 | Números aceitam vírgula decimal. | Robustez; na base atual todos os valores já vêm com ponto. |
| A6 | SalesForce: **1.025.349 linhas em branco descartadas** (identificadas pela ausência da chave). | O arquivo vai até 1.048.575 linhas e as linhas em branco trazem Frete e Chapa = 0; mantê-las criaria "zeros" falsos. |
| A7 | SalesForce: **7 linhas com chave incompleta descartadas** (6 com ID SAP mas sem Material/Expedição, cujos IDs não existem em COTAÇÕES; 1 com frete real de -116,7 mas sem ID SAP). | Sem os três campos não há cruzamento possível. O case proíbe usar `ID da Cotação` no lugar do ID SAP. Nenhuma cotação é afetada. |
| A8 | Registros do SalesForce que não aparecem em COTAÇÕES (≈18,9 mil chaves) ficam fora naturalmente pelo `left join`. | O case indica que "não se aplicam à base de Cotações". |
| A9 | COTAÇÕES não tem duplicatas exatas nem de chave; **nenhuma linha removida**. Linhas com o mesmo ID SAP e materiais diferentes são cotações distintas. | Verificado. |

## B. Cruzamento (itens 4.1 e 4.2)

| # | Decisão | Justificativa / impacto |
|---|---|---|
| B1 | Chave = ID da Cotação do SAP + Material + Cód. Expedição. `left join` com `validate="m:1"` e `assert len(antes) == len(depois)`. | Garante que COTAÇÕES não cresce (4.354 linhas antes e depois). Duas linhas casam só pelo ID, mas diferem em Material/Expedição; a chave composta as separa corretamente. |
| B2 | **Deduplicação**: (1) duplicatas exatas (mesma chave, Frete e Chapa) → 1 linha (43 removidas); (2) chaves com valores divergentes (8) → mantém a linha de **maior \|Frete Comercial\|**, desempate por maior Chapa; a Chapa vem da **mesma linha** do frete escolhido. | Nos 8 divergentes o conflito é sempre um valor real contra um placeholder (0 em 6 casos; -0,12 em 2). Em CIF, subestimar o frete subestima o componente de preço. Nos 2 casos com Chapa divergente, a linha de maior frete é a que traz Chapa 21,6, então a regra é coerente nos dois campos. Alternativas (média, mínimo \|Frete\|, última ocorrência) misturariam o placeholder ao valor real. A aba Auditoria sinaliza as chaves divergentes. |
| B3 | **Sem correspondência** (90 cotações): `Frete Comercial` e `Chapa` ficam **vazios**, nunca 0. A coluna `status_frete` (aba Auditoria) distingue "Sem correspondência no SalesForce", "Frete = 0 (informado)" e "Frete informado (diferente de 0)". | Exigência do case para o item 5.4. Vazio e 0 são distinguíveis também na própria aba Base consolidada. |
| B4 | O sinal do frete é mantido como vem (todos os valores do SalesForce são ≤ 0; negativo = componente deduzido do preço). | Sem transformação, para não inventar semântica. |
| B5 | O frete 0 informado é tratado como zero real no 5.4, mas a discussão aponta que o padrão (concentrado em 9 expedições) sugere falha de parametrização. | Não corrigir dados sem evidência; sinalizar o risco. |

## C. Janela de 30 dias (itens 4.3.1 e 4.3.2)

| # | Decisão | Justificativa / impacto |
|---|---|---|
| C1 | Data de referência: `Dt. Criação Sol.`. | Regra do case. |
| C2 | Janela **[d-30, d)**: inclui a data exatamente 30 dias antes e **exclui o próprio dia** (logo a linha em análise e qualquer cotação do mesmo dia). | O campo não tem hora; "anteriores à data da própria linha" não inclui o mesmo dia. Uma janela (d-30, d] incluiria o mesmo dia e dependeria da ordem de criação, que não é observável. |
| C3 | A métrica é calculada para **todas as linhas**, qualquer status/tipo da própria linha; os filtros se aplicam às linhas **contadas** na janela. | Conforme o enunciado ("cotações aprovadas dos tipos Banda e PrecoFixo dentro da janela"). |
| C4 | Elegível = `Status da Cotação` = Aprovada **e** `TipoCotação` ∈ {Banda, PrecoFixo} (literais). Prazo, FreteComercial e tipo nulo (88 linhas) ficam de fora. | Regra do case. O Status FLUXO SAP não é usado. |
| C5 | `Var. Preço Proposto` nula: conta como 0 na soma (4.3.2) e a cotação elegível continua contando em 4.3.1. | Na prática não há impacto: **todos os 206 nulos de Var são cotações Prazo (149) ou FreteComercial (57)**, que já estão fora do escopo. Não são dado faltante, são tipos sem variação de preço. |
| C6 | Sem elegíveis na janela → **0** (inteiro), nunca nulo. | Regra do case. |
| C7 | Início da base: usa só o histórico disponível, sem extrapolar. 2.848 das 4.354 linhas têm menos de 30 dias de histórico (flag `flag_janela_incompleta` na aba Auditoria). | A métrica é um **piso** nessas linhas. |
| C8 | Implementação vetorizada (somas acumuladas + `searchsorted`), validada **contra uma versão ingênua O(n²) em todas as 4.354 linhas** e por um teste com caso construído à mão (`tests/test_window.py`). | Confiança no resultado. |

## D. Análises (Parte 2)

| # | Decisão | Justificativa / impacto |
|---|---|---|
| D1 | **Desconto concedido = -(Var. Preço Proposto)**: valores negativos (3.907 linhas) são reduções de preço. Soma **líquida** (aumentos, 144 linhas, compensam reduções); coluna extra com o desconto **bruto** (só reduções). | Var = Preço Proposto - Preço Atual (conferido em todas as linhas). No top 10 não há aumentos, então bruto = líquido e o ranking não muda. |
| D2 | 5.1 considera cotações **Aprovadas** com Var informada. "Qtd. solicitações" mostra **todas** as cotações do cliente (qualquer status) e a coluna "Qtd. aprovadas c/ desconto" mostra as que entram na soma. | "Concedido" implica aprovação; mostrar as duas quantidades evita ambiguidade sobre "solicitações". Todos os tipos com Var entram (Prazo/FreteComercial não têm Var). |
| D3 | Duas visões no 5.1: **literal** (soma do campo, como o case define) e **normalizada em R$/t** (Embalagem "Saco" x 20). | O campo mistura R$/saco e R$/t. Evidência da conversão: preço mediano Tonelada / Saco = 21,7x (~20 sacos de 50 kg). Só 6 dos 10 clientes coincidem entre as visões. É uma inferência a confirmar com o cadastro de materiais. |
| D4 | Cliente = `Código do Cliente` (a base não traz nome). Recortes Região/Gestão = **top 10 dentro de cada grupo**. Nenhum cliente está em mais de uma Região; 4 estão em mais de uma Gestão e são ranqueados em cada uma. | Interpretação do pedido "mesmos três recortes". Norte (poucos clientes) e Zona Leste têm menos de 10 linhas no 5.1. |
| D5 | Desempate 5.1: maior nº de cotações aprovadas, depois código do cliente. | Ordem determinística. |
| D6 | **5.2**: a métrica 4.3.1 é por linha (cliente+material+expedição), então cada cliente é ranqueado pelo seu **pico**, tomado sobre todas as suas linhas. Desempates: maior desconto acumulado na linha do pico (Soma 4.3.2 mais negativa), depois mais cotações elegíveis no período, depois código. A coluna "Empate no corte" sinaliza quando há mais clientes empatados do que vagas. | Somar a coluna contaria a mesma cotação várias vezes. Alternativas (valor mais recente, contagem de aprovadas nos últimos 30 dias da base) respondem a outras perguntas. No total, 9 clientes empatam com pico 3 por 3 vagas. |
| D7 | **5.3**: conta cotações aprovadas por `Cliente Condição`; % sobre o total de aprovadas. Mostra também total de solicitações e taxa de aprovação (informação adicional). Nulos virariam "Não informado" (não ocorrem). | "Igual" tem 1 registro. |
| D8 | **5.4**: universo = `Incoterm` = CIF (todos os status; denominador = total CIF da expedição). Sensibilidade com só aprovadas na aba 5.4_Aprovadas. | O pedido fala em "cotações CIF"; a visão de aprovadas mostra o que já virou preço. |
| D9 | Cotações com Incoterm "Sem informação do Sales Force" (238) **não entram** no universo CIF, mas são listadas na aba 5.4_Incoterm_NI. | Não dá para afirmar que são CIF, mas 89 delas também não têm registro de frete: é um risco de subnotificação. |
| D10 | "Sem informação" = sem correspondência no SalesForce (Frete vazio). "Frete = 0 (informado)" = correspondência com frete 0. Existe também o status "Correspondência sem valor de frete", previsto no código, mas **não ocorre** nos dados. | Distinção exigida para o 5.4. Só 1 cotação CIF está sem informação (B237, aprovada); o SalesForce tem um registro com o mesmo ID SAP e material, mas expedição B118 (frete -105,90), provável divergência de cadastro. Não foi usado, pois a chave exige a expedição. |

## E. Limitações

- A base cobre 43 dias: a recorrência de 30 dias é provisória.
- Não há volume: `Var. Preço Proposto` é diferença de preço **unitário**, não R$ concedidos.
- As 88 cotações sem `TipoCotação` coincidem com as sem correspondência no SalesForce (88 de 90); o tipo não pode ser recuperado pelo SalesForce.
- Dados ilustrativos conforme o case; as conclusões são exemplos do método.
