"""Constantes e parâmetros do case (um único lugar para ajustar premissas)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"

# Abas e marcador usado para localizar o cabeçalho da base de Cotações
COT_SHEET = "Base"
SF_SHEET = "Base 2"
HEADER_MARKER = "ID da Cotação do SAP"

# Nomes de colunas
COL_ID = "ID da Cotação do SAP"
COL_MATERIAL_COT = "Material"
COL_MATERIAL_SF = "Material: Código do material"
COL_EXPED = "Cód. Expedição"
COL_CLIENTE = "Código do Cliente"
COL_DATA = "Dt. Criação Sol."
COL_STATUS = "Status da Cotação"
COL_TIPO = "TipoCotação"
COL_VAR = "Var. Preço Proposto"
COL_INCOTERM = "Incoterm"
COL_EMBALAGEM = "Embalagem"

# Colunas criadas na Parte 1 (nomes exigidos pelo case)
NEW_FRETE = "Frete Comercial"
NEW_CHAPA = "Chapa"
NEW_QTD_30D = "Qtd. cotações aprovadas 30d"
NEW_SOMA_30D = "Soma da variação de desconto 30d"

# Regras de negócio
STATUS_APROVADA = "aprovada"
TIPOS_ESCOPO = {"banda", "precofixo"}   # comparados em casefold
JANELA_DIAS = 30

# Conversão para R$/t usada apenas na visão "normalizada" do item 5.1
# (premissa: saco de 50 kg => 20 sacos por tonelada).
SACOS_POR_TONELADA = 20
