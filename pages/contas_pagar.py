import datetime
import os
from dotenv import load_dotenv
import pandas as pd
import streamlit as st
from supabase import Client, create_client

from services.conta_pagar_service import ContaPagarService
from services.formpag_service import FormaPagamentoService
from utils.inputs import aplicar_padrao_inputs

# Carrega variáveis de ambiente (.env)
load_dotenv()


@st.cache_resource
def init_supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        st.error("As variáveis SUPABASE_URL e SUPABASE_KEY não foram encontradas no .env.")
        st.stop()

    return create_client(url, key)


conta_service = ContaPagarService(init_supabase())

st.set_page_config(page_title="Contas a Pagar", layout="wide")
aplicar_padrao_inputs()

# Campos numéricos alinhados à direita
st.markdown("<style>input[type='number'] { text-align: right; }</style>", unsafe_allow_html=True)


def moeda(valor):
    """Formata um número no padrão R$ 1.234,56."""
    return f"R$ {float(valor or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data_br(valor):
    return pd.to_datetime(valor).strftime("%d/%m/%Y") if valor else "—"


def situacao_parcela(p, hoje):
    """ABERTA, VENCIDA (aberta com vencimento anterior a hoje) ou PAGA."""
    if p["situacao"] == "PAGA":
        return "PAGA"
    return "VENCIDA" if p["vencimento_dt"] < hoje else "ABERTA"


def calcular_encargos(valor, vencimento, data_pagamento, percentuais):
    """Juros (ao mês, proporcional aos dias de atraso), multa (atraso) e desconto (antecipação)."""
    dias = (data_pagamento - vencimento).days
    juros = multa = desconto = 0.0
    if dias > 0:
        multa = round(valor * percentuais["multa"] / 100, 2)
        juros = round(valor * percentuais["juros"] / 100 * dias / 30, 2)
    elif dias < 0:
        desconto = round(valor * percentuais["desconto"] / 100, 2)
    return juros, multa, desconto


hoje = datetime.date.today()

# Muda a key do grid após baixa/estorno para limpar a seleção
if "cp_versao_grid" not in st.session_state:
    st.session_state.cp_versao_grid = 0

st.caption("Financeiro")
st.title("Contas a Pagar")

parcelas = conta_service.listar()
for p in parcelas:
    p["vencimento_dt"] = pd.to_datetime(p["vencimento"]).date()
    p["status"] = situacao_parcela(p, hoje)
    compra = p.get("compras") or {}
    p["nota"] = f"{p['modelo']}/{p['serie']}/{p['numero']}"
    p["fornecedor"] = compra.get("fornecedor_nome", "")

# ---------------- INDICADORES ----------------
abertas = [p for p in parcelas if p["status"] != "PAGA"]
total_aberto = sum(float(p["valor"]) for p in abertas)
total_vencido = sum(float(p["valor"]) for p in abertas if p["status"] == "VENCIDA")
total_7_dias = sum(
    float(p["valor"]) for p in abertas if hoje <= p["vencimento_dt"] <= hoje + datetime.timedelta(days=7)
)
total_pago_mes = sum(
    float(p.get("valor_pago") or 0)
    for p in parcelas
    if p["status"] == "PAGA" and p.get("data_pagamento")
    and pd.to_datetime(p["data_pagamento"]).date().replace(day=1) == hoje.replace(day=1)
)

m1, m2, m3, m4 = st.columns(4)
m1.metric(f"Total em aberto ({len(abertas)} parcela(s))", moeda(total_aberto))
m2.metric(f"Vencido ({sum(1 for p in abertas if p['status'] == 'VENCIDA')} parcela(s))", moeda(total_vencido))
m3.metric("Vence nos próximos 7 dias", moeda(total_7_dias))
m4.metric("Pago neste mês", moeda(total_pago_mes))

st.markdown("---")

# ---------------- FILTROS ----------------
c_sit, c_de, c_ate, c_busca = st.columns([1, 1, 1, 2])
filtro_sit = c_sit.selectbox("Situação", ["Em aberto", "Vencidas", "Pagas", "Todas"], key="cp_filtro_sit")
venc_de = c_de.date_input("Vencimento de", value=None, format="DD/MM/YYYY", key="cp_venc_de")
venc_ate = c_ate.date_input("Vencimento até", value=None, format="DD/MM/YYYY", key="cp_venc_ate")
busca = c_busca.text_input("Buscar", placeholder="Número da nota ou fornecedor...", key="cp_busca").strip().upper()

filtradas = parcelas
if filtro_sit == "Em aberto":
    filtradas = [p for p in filtradas if p["status"] != "PAGA"]
elif filtro_sit == "Vencidas":
    filtradas = [p for p in filtradas if p["status"] == "VENCIDA"]
elif filtro_sit == "Pagas":
    filtradas = [p for p in filtradas if p["status"] == "PAGA"]
if venc_de:
    filtradas = [p for p in filtradas if p["vencimento_dt"] >= venc_de]
if venc_ate:
    filtradas = [p for p in filtradas if p["vencimento_dt"] <= venc_ate]
if busca:
    filtradas = [
        p for p in filtradas
        if busca in p["nota"].upper() or busca in p["fornecedor"].upper() or busca in p["fornecedor_cnpj_cpf"]
    ]

# ---------------- GRID ----------------
if not filtradas:
    st.info("Nenhuma parcela encontrada.")
    st.stop()

ICONE = {"ABERTA": "🟡 ABERTA", "VENCIDA": "🔴 VENCIDA", "PAGA": "🟢 PAGA"}
df = pd.DataFrame([
    {
        "Nota": p["nota"],
        "Fornecedor": f"{p['fornecedor']} ({p['fornecedor_cnpj_cpf']})",
        "Parcela": p["parcela"],
        "Emissão": pd.to_datetime((p.get("compras") or {}).get("data_emissao")).date(),
        "Vencimento": p["vencimento_dt"],
        "Valor": float(p["valor"]),
        "Forma": p.get("forma_pagamento") or "",
        "Situação": ICONE[p["status"]],
        "Pagamento": pd.to_datetime(p["data_pagamento"]).date() if p.get("data_pagamento") else None,
        "Valor pago": float(p["valor_pago"]) if p.get("valor_pago") is not None else None,
    }
    for p in filtradas
])
st.caption(f"{len(filtradas)} parcela(s) · Total: {moeda(df['Valor'].sum())}")
evento = st.dataframe(
    df,
    use_container_width=True,
    hide_index=True,
    selection_mode="single-row",
    on_select="rerun",
    key=f"grid_contas_pagar_{st.session_state.cp_versao_grid}",
    column_config={
        "Emissão": st.column_config.DateColumn(format="DD/MM/YYYY"),
        "Vencimento": st.column_config.DateColumn(format="DD/MM/YYYY"),
        "Valor": st.column_config.NumberColumn(format="R$ %.2f"),
        "Pagamento": st.column_config.DateColumn(format="DD/MM/YYYY"),
        "Valor pago": st.column_config.NumberColumn(format="R$ %.2f"),
    },
)

if not evento.selection.rows:
    st.caption("Selecione uma parcela para dar baixa ou ver o pagamento.")
    st.stop()

sel = filtradas[evento.selection.rows[0]]
valor = float(sel["valor"])
st.markdown("---")
st.subheader(f"Parcela {sel['parcela']} – Nota {sel['nota']} – {sel['fornecedor']}")
st.write(
    f"**Vencimento:** {data_br(sel['vencimento'])} · **Valor:** {moeda(valor)} · "
    f"**Condição:** {(sel.get('compras') or {}).get('condicao_pagamento') or '—'} · "
    f"**Situação:** {ICONE[sel['status']]}"
)

# ---------------- PARCELA PAGA: DADOS DA BAIXA + ESTORNO ----------------
if sel["status"] == "PAGA":
    with st.container(border=True):
        st.write("**Dados do pagamento**")
        st.markdown(
            "<table style='width:100%;text-align:right'>"
            "<tr><th style='text-align:right'>Data pagamento</th><th style='text-align:right'>Valor</th>"
            "<th style='text-align:right'>Juros</th><th style='text-align:right'>Multa</th>"
            "<th style='text-align:right'>Desconto</th><th style='text-align:right'>Valor pago</th></tr>"
            f"<tr><td>{data_br(sel['data_pagamento'])}</td><td>{moeda(valor)}</td>"
            f"<td>{moeda(sel.get('juros'))}</td><td>{moeda(sel.get('multa'))}</td>"
            f"<td>- {moeda(sel.get('desconto'))}</td><td><b>{moeda(sel.get('valor_pago'))}</b></td></tr></table>",
            unsafe_allow_html=True,
        )
        st.write(f"**Forma de pagamento:** {sel.get('forma_pagamento_baixa') or '—'}")
        if sel.get("observacao_baixa"):
            st.write(f"**Observação:** {sel['observacao_baixa']}")
        if sel.get("data_baixa"):
            registrada = datetime.datetime.fromisoformat(sel["data_baixa"]).astimezone()  # horário local
            st.caption(f"Baixa registrada em {registrada.strftime('%d/%m/%Y %H:%M')}")

        if st.button("Estornar baixa", key=f"btn_estornar_{sel['id']}"):
            ok, msg = conta_service.estornar(int(sel["id"]))
            if ok:
                st.toast(msg)
                st.session_state.cp_versao_grid += 1
                st.rerun()
            else:
                st.error(msg)
    st.stop()

# ---------------- PARCELA EM ABERTO: BAIXA ----------------
pid = sel["id"]
percentuais = conta_service.percentuais_condicao((sel.get("compras") or {}).get("condicao_pagamento_id"))

with st.container(border=True):
    st.write("**Dar baixa (pagamento)**")

    c_data, c_forma = st.columns(2)
    data_pagamento = c_data.date_input(
        "Data do pagamento *", value=hoje, max_value=hoje, format="DD/MM/YYYY", key=f"cp_data_pag_{pid}"
    )
    formas = FormaPagamentoService.listar_todas(apenas_ativos=True) or []
    opcoes_forma = [f["forma_pagamento"] for f in formas if f.get("forma_pagamento")]
    forma_parcela = sel.get("forma_pagamento")
    if forma_parcela and forma_parcela not in opcoes_forma:
        opcoes_forma.insert(0, forma_parcela)
    forma = c_forma.selectbox(
        "Forma de pagamento *", opcoes_forma or [""],
        index=opcoes_forma.index(forma_parcela) if forma_parcela in opcoes_forma else 0,
        key=f"cp_forma_{pid}",
    )

    # Encargos sugeridos pela condição de pagamento; as keys incluem a data para recalcular ao alterá-la
    juros_sug, multa_sug, desc_sug = calcular_encargos(valor, sel["vencimento_dt"], data_pagamento, percentuais)
    dias = (data_pagamento - sel["vencimento_dt"]).days
    if dias > 0:
        texto = f"Pagamento com {dias} dia(s) de atraso"
        if percentuais["multa"] or percentuais["juros"]:
            texto += (f" – multa de {percentuais['multa']:.2f}% e "
                      f"juros de {percentuais['juros']:.2f}% ao mês da condição de pagamento")
        st.caption(texto + ".")
    elif dias < 0 and percentuais["desconto"]:
        st.caption(f"Pagamento antecipado em {-dias} dia(s) – desconto de {percentuais['desconto']:.2f}%.")

    c_j, c_m, c_d = st.columns(3)
    juros = c_j.number_input("Juros (R$)", min_value=0.0, value=juros_sug, step=0.01, format="%.2f",
                             key=f"cp_juros_{pid}_{data_pagamento}")
    multa = c_m.number_input("Multa (R$)", min_value=0.0, value=multa_sug, step=0.01, format="%.2f",
                             key=f"cp_multa_{pid}_{data_pagamento}")
    desconto = c_d.number_input("Desconto (R$)", min_value=0.0, value=desc_sug, step=0.01, format="%.2f",
                                key=f"cp_desc_{pid}_{data_pagamento}")

    observacao = st.text_area("Observação", key=f"cp_obs_{pid}")

    valor_pago = round(valor + juros + multa - desconto, 2)
    st.markdown(
        f"<div style='text-align:right'>Valor da parcela: {moeda(valor)} + juros {moeda(juros)} + "
        f"multa {moeda(multa)} - desconto {moeda(desconto)}<br>"
        f"<b>Valor pago: {moeda(valor_pago)}</b></div>",
        unsafe_allow_html=True,
    )

    if st.button("Confirmar baixa", type="primary", key=f"btn_baixar_{pid}"):
        if not forma:
            st.error("Selecione a forma de pagamento.")
        elif valor_pago <= 0:
            st.error("O valor pago deve ser maior que zero.")
        else:
            ok, res = conta_service.baixar(int(pid), {
                "data_pagamento": data_pagamento,
                "juros": juros,
                "multa": multa,
                "desconto": desconto,
                "forma_pagamento": forma,
                "observacao": observacao,
            })
            if ok:
                st.toast(f"Baixa da parcela {sel['parcela']} registrada: {moeda(valor_pago)}.")
                st.session_state.cp_versao_grid += 1
                st.rerun()
            else:
                st.error(f"Erro ao dar baixa: {res}")
