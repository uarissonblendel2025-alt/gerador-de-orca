import streamlit as st
import pandas as pd
from fpdf import FPDF
from datetime import datetime
import sqlite3
import os

# ==========================================================
# CONFIGURAÇÕES GERAIS
# ==========================================================
st.set_page_config(
    page_title="Design Ambiente — Orçamentos Técnicos",
    layout="wide"
)

CAMINHO_LOGO = "logo.png"
DB_PATH = "vendas_design.db"

# ==========================================================
# BANCO DE DADOS (COM CORREÇÃO DE MIGRAÇÃO)
# ==========================================================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Tabela principal de orçamentos
    c.execute("""
        CREATE TABLE IF NOT EXISTS orcamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT,
            cliente TEXT,
            total REAL,
            data TEXT,
            status TEXT DEFAULT 'ORÇAMENTO'
        )
    """)

    # VERIFICAÇÃO DE COLUNA (Resolve o erro KeyError: status)
    c.execute("PRAGMA table_info(orcamentos)")
    colunas = [col[1] for col in c.fetchall()]
    if 'status' not in colunas:
        c.execute("ALTER TABLE orcamentos ADD COLUMN status TEXT DEFAULT 'ORÇAMENTO'")
        conn.commit()

    # Tabela de Ordens de Serviço (OS)
    c.execute("""
        CREATE TABLE IF NOT EXISTS ordens_servico (
            os_id INTEGER PRIMARY KEY AUTOINCREMENT,
            orcamento_numero TEXT,
            cliente TEXT,
            total REAL,
            data_abertura TEXT,
            status TEXT DEFAULT 'ABERTA'
        )
    """)

    conn.commit()
    conn.close()


def salvar_orcamento(numero, cliente, total):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO orcamentos (numero, cliente, total, data, status) VALUES (?,?,?,?,?)",
        (numero, cliente, total, datetime.now().strftime("%d/%m/%Y %H:%M"), 'ORÇAMENTO')
    )
    conn.commit()
    conn.close()


def listar_orcamentos():
    conn = sqlite3.connect(DB_PATH)
    # Buscamos as colunas explicitamente
    df = pd.read_sql_query("SELECT id, numero, cliente, total, data, status FROM orcamentos ORDER BY id DESC", conn)
    conn.close()
    return df


def abrir_ordem_servico(orcamento_numero, cliente, total):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        INSERT INTO ordens_servico (orcamento_numero, cliente, total, data_abertura)
        VALUES (?,?,?,?)
    """, (orcamento_numero, cliente, total, datetime.now().strftime("%d/%m/%Y %H:%M")))

    c.execute("""
        UPDATE orcamentos 
        SET status = 'APROVADO - OS ABERTA' 
        WHERE numero = ?
    """, (orcamento_numero,))

    conn.commit()
    conn.close()


init_db()

# ==========================================================
# ESTADO DA SESSÃO
# ==========================================================
if "lista_itens" not in st.session_state:
    st.session_state.lista_itens = []

# ==========================================================
# SIDEBAR — CONFIGURAÇÕES + RESUMO
# ==========================================================
with st.sidebar:
    if os.path.exists(CAMINHO_LOGO):
        st.image(CAMINHO_LOGO, use_container_width=True)

    st.title("⚙️ Configurações")

    vendedor = st.text_input("Responsável Técnico", "Edson Jone")
    contato_vendedor = st.text_input("Contato Responsável", "(61) 98100-0714")

    validade = st.slider("Validade do orçamento (dias)", 1, 15, 5)
    desconto = st.number_input("Desconto opcional (R$)", min_value=0.0, step=10.0)

    st.markdown("---")
    st.subheader("📊 Resumo rápido")

    if st.session_state.lista_itens:
        df_temp = pd.DataFrame(st.session_state.lista_itens)
        total_temp = df_temp["VALOR PARCIAL"].sum()

        st.metric("Itens no orçamento", len(st.session_state.lista_itens))
        st.metric("Total bruto", f"R$ {total_temp:,.2f}")
        st.metric("Total com desconto", f"R$ {total_temp - desconto:,.2f}")
    else:
        st.info("Nenhum item adicionado ainda.")

    if st.button("🗑️ Limpar Rascunho"):
        st.session_state.lista_itens = []
        st.rerun()

# ==========================================================
# CABEÇALHO PRINCIPAL
# ==========================================================
st.title("📄 Emissor de Orçamento Técnico — Design Ambiente")
orcamento_numero = datetime.now().strftime("DA-%Y%m%d-%H%M")

# ==========================================================
# DADOS DO CLIENTE
# ==========================================================
with st.expander("👤 DADOS DO CLIENTE", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        cliente_nome = st.text_input("CLIENTE *")
        email_cliente = st.text_input("E-MAIL")
        telefone_cliente = st.text_input("TELEFONE *", placeholder="(61) 9xxxx-xxxx")

    with c2:
        endereco_cliente = st.text_area("ENDEREÇO COMPLETO", height=90)
        cidade_cliente = st.text_input("CIDADE")
        forma_pagto = st.selectbox("FORMA DE PAGAMENTO", ["Pix", "Cartão", "Dinheiro"])

# ==========================================================
# ITENS DO ORÇAMENTO
# ==========================================================
with st.expander("🛠️ DETALHAMENTO DO PROJETO", expanded=True):
    c_qtd, c_desc, c_val = st.columns([1, 3, 1])
    with c_qtd:
        qtd = st.number_input("UNIDADE (Qtd)", min_value=1.0, step=1.0)
    with c_desc:
        desc = st.text_input("DESCRIÇÃO DO ITEM")
    with c_val:
        val_unit = st.number_input("VALOR UNITÁRIO (R$)", min_value=0.0)

    if st.button("➕ Adicionar Item"):
        if not desc.strip():
            st.warning("⚠️ Descreva o item antes de adicionar.")
        elif val_unit <= 0:
            st.warning("⚠️ O valor unitário precisa ser maior que zero.")
        else:
            subtotal_item = qtd * val_unit
            st.session_state.lista_itens.append({
                "UNIDADE": int(qtd),
                "DESCRIÇÃO": desc.upper(),
                "VALOR UNITÁRIO": val_unit,
                "VALOR PARCIAL": subtotal_item
            })
            st.success("✅ Item adicionado!")

# ==========================================================
# LISTAGEM DOS ITENS
# ==========================================================
if st.session_state.lista_itens:
    df_itens = pd.DataFrame(st.session_state.lista_itens)
    st.markdown("### 📋 Itens do orçamento")

    for i, row in df_itens.iterrows():
        cols = st.columns([1, 4, 1, 0.7])
        cols[0].write(f"**{row['UNIDADE']} un**")
        cols[1].write(row['DESCRIÇÃO'])
        cols[2].write(f"**R$ {row['VALOR PARCIAL']:,.2f}**")
        if cols[3].button("❌", key=f"del_{i}"):
            st.session_state.lista_itens.pop(i)
            st.rerun()

    total_final = df_itens["VALOR PARCIAL"].sum() - desconto
    st.subheader(f"VALOR TOTAL FINAL: R$ {total_final:,.2f}")

# ==========================================================
# GERAÇÃO DO PDF
# ==========================================================
    if st.button("🚀 FINALIZAR E GERAR PDF", use_container_width=True):
        if not cliente_nome.strip() or not telefone_cliente.strip():
            st.error("❌ Preencha os campos obrigatórios (*) do cliente.")
        else:
            pdf = FPDF()
            pdf.add_page()
            if os.path.exists(CAMINHO_LOGO):
                pdf.image(CAMINHO_LOGO, 10, 10, 48)
            
            pdf.set_font("Arial", 'B', 14)
            pdf.set_xy(140, 15)
            pdf.cell(60, 10, "ORÇAMENTO TÉCNICO", ln=True, align='R')
            
            pdf.ln(25)
            pdf.set_fill_color(240, 240, 240)
            pdf.set_font("Arial", 'B', 10)
            pdf.cell(0, 8, " DADOS DO CLIENTE", fill=True, ln=True)
            pdf.set_font("Arial", size=9)
            pdf.cell(100, 6, f"CLIENTE: {cliente_nome.upper()}")
            pdf.cell(90, 6, f"E-MAIL: {email_cliente.upper()}", ln=True)
            pdf.cell(0, 6, f"FONE: {telefone_cliente} | PAGAMENTO: {forma_pagto.upper()}", ln=True)

            # Tabela
            pdf.ln(5)
            pdf.set_font("Arial", 'B', 9)
            pdf.cell(20, 10, "QTD", border=1, align='C')
            pdf.cell(100, 10, "DESCRIÇÃO", border=1)
            pdf.cell(35, 10, "UNITÁRIO", border=1, align='C')
            pdf.cell(35, 10, "PARCIAL", border=1, align='C', ln=True)
            
            pdf.set_font("Arial", size=9)
            for _, r in df_itens.iterrows():
                pdf.cell(20, 10, str(r['UNIDADE']), border=1, align='C')
                pdf.cell(100, 10, f" {r['DESCRIÇÃO']}", border=1)
                pdf.cell(35, 10, f"R$ {r['VALOR UNITÁRIO']:,.2f}", border=1, align='C')
                pdf.cell(35, 10, f"R$ {r['VALOR PARCIAL']:,.2f}", border=1, align='C', ln=True)

            pdf.set_font("Arial", 'B', 10)
            pdf.cell(155, 10, "TOTAL FINAL: ", border=1, align='R')
            pdf.cell(35, 10, f"R$ {total_final:,.2f}", border=1, align='C', ln=True)
            
            salvar_orcamento(orcamento_numero, cliente_nome, total_final)
            pdf.output("temp_orc.pdf")
            with open("temp_orc.pdf", "rb") as f:
                st.download_button("📥 Baixar PDF", f, file_name=f"Orcamento_{cliente_nome}.pdf", use_container_width=True)
            
            if st.button("📋 ABRIR ORDEM DE SERVIÇO (OS)"):
                abrir_ordem_servico(orcamento_numero, cliente_nome, total_final)
                st.success("OS Aberta!")

# ==========================================================
# DASHBOARD FINANCEIRO (CORREÇÃO DE KEYERROR AQUI)
# ==========================================================
st.markdown("---")
st.title("📊 DASHBOARD FINANCEIRO")

df_hist = listar_orcamentos()

if not df_hist.empty:
    c1, c2, c3 = st.columns(3)
    c1.metric("💰 Faturamento total", f"R$ {df_hist['total'].sum():,.2f}")
    c2.metric("📄 Total de orçamentos", len(df_hist))
    c3.metric("🎯 Ticket médio", f"R$ {df_hist['total'].mean():,.2f}")

    st.subheader("📁 Histórico de Orçamentos")
    
    # Selecionamos apenas as colunas que existem no DataFrame para evitar erros
    colunas_validas = [col for col in ["numero", "cliente", "total", "data", "status"] if col in df_hist.columns]
    st.dataframe(df_hist[colunas_validas], use_container_width=True)
else:
    st.info("Ainda não há dados para o dashboard.")

# ==========================================================
# PAINEL DE ORDENS DE SERVIÇO
# ==========================================================
st.markdown("---")
st.title("🗂️ ORDENS DE SERVIÇO (OS)")
conn = sqlite3.connect(DB_PATH)
try:
    df_os = pd.read_sql_query("SELECT * FROM ordens_servico ORDER BY os_id DESC", conn)
    if not df_os.empty:
        st.dataframe(df_os, use_container_width=True)
    else:
        st.info("Nenhuma OS aberta ainda.")
except:
    st.info("Tabela de OS não encontrada.")
finally:
    conn.close()