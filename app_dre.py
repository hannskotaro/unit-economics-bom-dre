from contextlib import closing
import sqlite3
import textwrap

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from setup_db import DB_PATH, criar_banco

CINZA_CLARO, CINZA_MEDIO, CINZA_ESCURO = "#D9D9D9", "#A6A6A6", "#737373"
AZUL_NEUTRO, VERMELHO_ALARME = "#2B5C8A", "#C0392B"


def quebrar_rotulo(texto, largura=25):
    return "<br>".join(textwrap.wrap(str(texto), width=largura))


def calcular_unit_economics(db_path=DB_PATH):
    """Lê o catálogo e a ficha técnica (BOM) no SQLite e calcula DRE unitária e margem/hora."""
    if not db_path.exists():
        criar_banco(db_path)

    with closing(sqlite3.connect(db_path)) as conn:
        df_bruto = pd.read_sql(
            """
            SELECT
                cs.id_servico, cs.nome_servico, cs.categoria_servico, cs.preco_venda, cs.tempo_estimado_horas,
                ie.nome_produto, fts.quantidade_utilizada, ie.unidade_medida, ie.preco_embalagem, ie.tamanho_embalagem,
                (ie.preco_embalagem / ie.tamanho_embalagem) * fts.quantidade_utilizada AS custo_insumo_fracionado
            FROM catalogo_servicos cs
            JOIN ficha_tecnica_servico fts ON cs.id_servico = fts.id_servico
            JOIN insumos_estetica ie ON fts.id_produto = ie.id_produto
            """,
            conn,
        )
        prm = dict(conn.execute("SELECT chave, valor FROM parametros").fetchall())

    df = (
        df_bruto.groupby(
            ["id_servico", "nome_servico", "categoria_servico", "preco_venda", "tempo_estimado_horas"]
        )
        .agg(cpv_insumos=("custo_insumo_fracionado", "sum"))
        .reset_index()
    )

    # Mao de obra CLT: fixo rateado por hora produtiva + comissao sobre a MC antes da MO, ambos com encargos.
    # ponytail: fixo rateado assume ocupacao_esperada constante; ociosidade real eleva o custo/hora. Upgrade: volume por servico.
    horas_produtivas = prm["horas_contratadas_mes"] * prm["ocupacao_esperada"]
    custo_hora_fixo = prm["salario_fixo"] * prm["encargos_fator"] / horas_produtivas

    df["das"] = df["preco_venda"] * prm["das_pct"]
    df["mc_antes_mo"] = df["preco_venda"] - df["das"] - df["cpv_insumos"]
    df["mo_fixa"] = df["tempo_estimado_horas"] * custo_hora_fixo
    df["mo_comissao"] = prm["comissao_pct"] * df["mc_antes_mo"] * prm["dsr_fator"] * prm["encargos_fator"]
    df["cpv_mao_de_obra"] = df["mo_fixa"] + df["mo_comissao"]
    # Margem apos MO fixa rateada: margem de capacidade (nao MC pura).
    df["margem_liquida"] = df["mc_antes_mo"] - df["cpv_mao_de_obra"]
    df["margem_pct"] = df["margem_liquida"] / df["preco_venda"] * 100
    df["margem_por_hora"] = df["margem_liquida"] / df["tempo_estimado_horas"]

    fecha = df["das"] + df["cpv_insumos"] + df["cpv_mao_de_obra"] + df["margem_liquida"]
    assert (fecha - df["preco_venda"]).abs().max() < 0.01, "DRE unitaria nao fecha com o preco"

    return df_bruto, df.sort_values(by="margem_pct", ascending=True), prm


@st.cache_data
def carregar_dados_em_cache(_mtime):
    return calcular_unit_economics(DB_PATH)


def renderizar_dashboard():
    st.set_page_config(page_title="Unit Economics & Ficha Técnica (BOM)", layout="wide")
    if not DB_PATH.exists():
        criar_banco(DB_PATH)

    df_detalhe, df_unit, prm = carregar_dados_em_cache(DB_PATH.stat().st_mtime)

    meta = prm["meta_margem_pct"] * 100
    abaixo_meta = df_unit["margem_pct"] < meta
    pior = df_unit.iloc[0]
    melhor_hora = df_unit.loc[df_unit["margem_por_hora"].idxmax()]

    st.title("Unit Economics: Controle de Margem por Serviço")
    st.caption(
        f"Preço de venda deduzido de DAS ({prm['das_pct']:.0%}), custo direto de insumos (BOM) e "
        f"mão de obra CLT (fixo de R$ {prm['salario_fixo']:,.0f} rateado por hora produtiva + comissão de {prm['comissao_pct']:.0%})."
    )

    col_kpi1, col_kpi2, col_kpi3 = st.columns(3)
    col_kpi1.metric(
        "Pior margem",
        f"{pior['margem_pct']:.1f}%",
        f"{pior['margem_pct'] - meta:+.1f} p.p. vs meta de {meta:.0f}%: {pior['nome_servico']}",
        delta_color="normal",
    )
    col_kpi2.metric(
        "Serviços abaixo da meta",
        f"{int(abaixo_meta.sum())} de {len(df_unit)}",
        f"Meta mínima: {meta:.0f}% de margem",
        delta_color="off",
    )
    col_kpi3.metric(
        "Maior margem por hora",
        f"R$ {melhor_hora['margem_por_hora']:,.0f}/h",
        f"Destaque: {melhor_hora['nome_servico']}",
        delta_color="normal",
    )

    st.divider()

    st.subheader(
        f"{pior['nome_servico']} retém {pior['margem_pct']:.0f}% do preço; "
        "insumos, mão de obra e DAS consomem o restante"
    )
    st.caption(
        f"Cada barra soma 100% do preço de venda. Vermelho = margem abaixo da meta de {meta:.0f}%."
    )
    fig_barras = go.Figure()
    df_unit_plot = df_unit.copy()
    df_unit_plot["rotulo_servico"] = df_unit_plot["nome_servico"].apply(lambda s: quebrar_rotulo(s, 30))
    for col, nome, cor in [
        ("das", "DAS", CINZA_CLARO),
        ("cpv_insumos", "Insumos", CINZA_MEDIO),
        ("cpv_mao_de_obra", "Mão de obra", CINZA_ESCURO),
    ]:
        pct = df_unit_plot[col] / df_unit_plot["preco_venda"] * 100
        fig_barras.add_trace(
            go.Bar(
                y=df_unit_plot["rotulo_servico"],
                x=pct,
                name=nome,
                orientation="h",
                marker_color=cor,
                text=pct.map("{:.0f}%".format),
                textposition="inside",
                textfont_color="white" if cor == CINZA_ESCURO else "black",
                customdata=df_unit_plot["nome_servico"],
                hovertemplate="<b>%{customdata}</b><br>" + nome + ": %{x:.1f}%<extra></extra>",
            )
        )
    fig_barras.add_trace(
        go.Bar(
            y=df_unit_plot["rotulo_servico"],
            x=df_unit_plot["margem_pct"],
            name="Margem",
            orientation="h",
            marker_color=[VERMELHO_ALARME if b else AZUL_NEUTRO for b in abaixo_meta],
            text=df_unit_plot["margem_pct"].map("{:.0f}%".format),
            textposition="inside",
            textfont_color="white",
            customdata=df_unit_plot["nome_servico"],
            hovertemplate="<b>%{customdata}</b><br>Margem: %{x:.1f}%<extra></extra>",
        )
    )
    fig_barras.update_layout(
        barmode="stack",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(title="% do preço de venda", range=[0, 100], showgrid=False),
        yaxis=dict(autorange="reversed", title="", showgrid=False, automargin=True),
        margin=dict(t=30, b=10, r=20),
        uniformtext=dict(minsize=9, mode="hide"),
    )
    st.plotly_chart(fig_barras)

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        df_hora = df_unit.sort_values("margem_por_hora", ascending=False).copy()
        df_hora["rotulo_servico"] = df_hora["nome_servico"].apply(lambda s: quebrar_rotulo(s, 22))
        pior_hora = df_hora.iloc[-1]
        if pior_hora["margem_por_hora"] > 0:
            razao = f"{melhor_hora['margem_por_hora'] / pior_hora['margem_por_hora']:.1f}x mais"
        else:
            razao = "mais"
        st.subheader(f"{melhor_hora['nome_servico']} rende {razao} por hora que {pior_hora['nome_servico']}")
        fig_hora = px.bar(
            df_hora,
            y="rotulo_servico",
            x="margem_por_hora",
            text_auto=",.0f",
            orientation="h",
            custom_data=["nome_servico"],
        )
        fig_hora.update_traces(
            marker_color=[CINZA_ESCURO] * (len(df_hora) - 1) + [VERMELHO_ALARME],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="<b>%{customdata[0]}</b><br>Margem por hora: R$ %{x:,.0f}/h<extra></extra>",
        )
        fig_hora.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(title="R$ de margem por hora de trabalho", showgrid=False),
            yaxis=dict(autorange="reversed", title="", showgrid=False, automargin=True),
            margin=dict(t=10, b=10, r=30),
        )
        st.plotly_chart(fig_hora)

    with col2:
        servico_selecionado = st.selectbox("Auditar o CPV de insumos do serviço:", df_unit["nome_servico"].tolist())
        df_filtrado = (
            df_detalhe[df_detalhe["nome_servico"] == servico_selecionado]
            .sort_values(by="custo_insumo_fracionado", ascending=False)
            .copy()
        )
        df_filtrado["rotulo_produto"] = df_filtrado["nome_produto"].apply(lambda s: quebrar_rotulo(s, 24))
        maior = df_filtrado.iloc[0]
        st.subheader(
            f"{maior['nome_produto']} responde por "
            f"{maior['custo_insumo_fracionado'] / df_filtrado['custo_insumo_fracionado'].sum():.0%} do CPV de insumos"
        )

        fig_composicao = px.bar(
            df_filtrado,
            x="custo_insumo_fracionado",
            y="rotulo_produto",
            orientation="h",
            text="custo_insumo_fracionado",
            custom_data=["nome_produto"],
        )
        fig_composicao.update_traces(
            texttemplate="R$ %{text:,.2f}",
            textposition="outside",
            marker_color=CINZA_ESCURO,
            cliponaxis=False,
            hovertemplate="<b>%{customdata[0]}</b><br>Custo fracionado: R$ %{x:,.2f}<extra></extra>",
        )
        fig_composicao.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            xaxis_title="Custo Fracionado (R$)",
            yaxis_title="",
            xaxis=dict(range=[0, df_filtrado["custo_insumo_fracionado"].max() * 1.25], showgrid=False),
            yaxis=dict(autorange="reversed", title="", showgrid=False, automargin=True),
            margin=dict(t=10, b=10, r=35),
        )
        st.plotly_chart(fig_composicao)

    with st.expander("Visualizar DRE Unitária (Tabela Completa)"):
        mapa_colunas = {
            "nome_servico": "Serviço",
            "preco_venda": "Preço de Venda",
            "das": "Imposto (DAS)",
            "cpv_insumos": "Insumos",
            "cpv_mao_de_obra": "Mão de Obra",
            "margem_liquida": "Margem Líquida",
            "margem_pct": "Margem (%)",
            "margem_por_hora": "Margem por Hora",
        }
        df_tabela = df_unit[list(mapa_colunas.keys())].rename(columns=mapa_colunas)
        st.dataframe(
            df_tabela.style.format(
                {
                    "Preço de Venda": "R$ {:,.0f}",
                    "Imposto (DAS)": "R$ {:,.0f}",
                    "Insumos": "R$ {:,.0f}",
                    "Mão de Obra": "R$ {:,.0f}",
                    "Margem Líquida": "R$ {:,.0f}",
                    "Margem (%)": "{:.1f}%",
                    "Margem por Hora": "R$ {:,.0f}/h",
                }
            ),
            hide_index=True,
        )
        st.caption("Fórmula: Margem Líquida = Preço de Venda − Imposto (DAS) − Custo de Insumos − Mão de Obra do Detailer.")


if __name__ == "__main__":
    renderizar_dashboard()
