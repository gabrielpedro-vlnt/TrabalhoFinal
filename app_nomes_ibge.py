"""Aplicação 1: análise da popularidade de nomes no Brasil usando a API do IBGE."""

from __future__ import annotations

import requests
import pandas as pd
import plotly.express as px
import streamlit as st


IBGE_BASE_URL = "https://servicodados.ibge.gov.br/api/v2/censos/nomes"
IBGE_LOCALIDADES_URL = "https://servicodados.ibge.gov.br/api/v1/localidades"
REQUEST_TIMEOUT = 15


@st.cache_data(ttl=3600, show_spinner=False)
def consultar_nome(nome: str) -> list[dict]:
    """Consulta a frequência nacional de um nome na API de Nomes do IBGE."""
    resposta = requests.get(f"{IBGE_BASE_URL}/{nome}", timeout=REQUEST_TIMEOUT)
    if resposta.status_code == 404:
        return []
    resposta.raise_for_status()
    dados = resposta.json()
    return dados if isinstance(dados, list) else []


@st.cache_data(ttl=86400, show_spinner=False)
def listar_localidades(tipo: str) -> list[dict]:
    """Obtém da API do IBGE os códigos e nomes das regiões ou estados."""
    resposta = requests.get(f"{IBGE_LOCALIDADES_URL}/{tipo}", timeout=REQUEST_TIMEOUT)
    resposta.raise_for_status()
    dados = resposta.json()
    return dados if isinstance(dados, list) else []


@st.cache_data(ttl=3600, show_spinner=False)
def consultar_nome_por_local(nome: str, localidades: tuple[tuple[int, str], ...]) -> list[dict]:
    """Consulta o nome em cada código de localidade retornado pelo IBGE."""
    resultados = []
    for codigo, nome_localidade in localidades:
        resposta = requests.get(
            f"{IBGE_BASE_URL}/{nome}",
            params={"localidade": codigo},
            timeout=REQUEST_TIMEOUT,
        )
        if resposta.status_code == 404:
            continue
        resposta.raise_for_status()
        dados = resposta.json()
        if dados:
            dados[0]["nome_localidade"] = nome_localidade
            resultados.append(dados[0])
    return resultados


def extrair_frequencia_nacional(dados: list[dict]) -> int | None:
    """Obtém a frequência do primeiro período nacional retornado pela API."""
    if not dados:
        return None
    registros = dados[0].get("res", [])
    if not registros:
        return None
    return sum(int(registro.get("frequencia", 0)) for registro in registros)


def montar_serie_temporal(dados: list[dict]) -> pd.DataFrame:
    """Transforma a resposta da API em tabela adequada ao gráfico por década."""
    registros = dados[0].get("res", []) if dados else []
    linhas = []
    for registro in registros:
        periodo = registro.get("periodo", "")
        linhas.append(
            {
                "Década/período": periodo,
                "Frequência": int(registro.get("frequencia", 0)),
            }
        )
    return pd.DataFrame(linhas)


def montar_serie_localidade(dados: list[dict]) -> pd.DataFrame:
    """Consolida a resposta por unidade federativa ou região."""
    linhas = []
    for bloco in dados:
        nome_localidade = bloco.get("nome_localidade", "Localidade desconhecida")
        registros = bloco.get("res", [])
        frequencia = sum(int(item.get("frequencia", 0)) for item in registros)
        linhas.append({"Localidade": nome_localidade, "Frequência": frequencia})
    return pd.DataFrame(linhas).sort_values("Frequência", ascending=False)


def exibir_nome(nome: str, dados: list[dict]) -> None:
    """Renderiza os indicadores e gráficos de um nome."""
    frequencia = extrair_frequencia_nacional(dados)
    temporal = montar_serie_temporal(dados)
    st.subheader(nome.title())
    if frequencia is None or temporal.empty:
        st.warning("A API não retornou dados para esse nome.")
        return
    st.metric("Frequência nacional disponível", f"{frequencia:,}".replace(",", "."))
    grafico = px.line(
        temporal,
        x="Década/período",
        y="Frequência",
        markers=True,
        title=f"Frequência de {nome.title()} por período",
    )
    grafico.update_layout(xaxis_title="Período", yaxis_title="Pessoas registradas")
    st.plotly_chart(grafico, use_container_width=True)


def main() -> None:
    st.set_page_config(page_title="Nomes no Brasil | IBGE", page_icon="📊", layout="wide")
    st.title("📊 Popularidade de nomes no Brasil")
    st.caption("Dados obtidos em tempo real pela API de Nomes do IBGE.")

    nome_principal = st.text_input("Digite um nome", value="Maria", key="nome_principal").strip()
    nome_comparacao = st.text_input("Nome para comparação (opcional)", value="João", key="nome_comparacao").strip()
    consultar = st.button("Consultar nomes", type="primary")

    if consultar or nome_principal:
        nomes = [nome_principal]
        if nome_comparacao and nome_comparacao.casefold() != nome_principal.casefold():
            nomes.append(nome_comparacao)
        try:
            respostas = {nome: consultar_nome(nome) for nome in nomes if nome}
        except requests.RequestException as erro:
            st.error(f"Não foi possível conectar à API do IBGE: {erro}")
            return

        if len(respostas) == 1:
            exibir_nome(nome_principal, respostas[nome_principal])
        else:
            colunas = st.columns(len(respostas))
            for coluna, (nome, dados) in zip(colunas, respostas.items()):
                with coluna:
                    exibir_nome(nome, dados)

        st.divider()
        st.subheader("Distribuição geográfica")
        local_nome = st.selectbox("Nome para consultar por localidade", list(respostas))
        abrangencia = st.radio("Abrangência", ["Estados", "Regiões"], horizontal=True)
        tipo_localidade = "estados" if abrangencia == "Estados" else "regioes"
        try:
            localidades_api = listar_localidades(tipo_localidade)
            localidades = tuple((int(item["id"]), item["nome"]) for item in localidades_api)
            dados_localidade = consultar_nome_por_local(local_nome, localidades)
        except requests.RequestException as erro:
            st.error(f"Falha na consulta geográfica: {erro}")
            return
        tabela = montar_serie_localidade(dados_localidade)
        if tabela.empty:
            st.info("A API não retornou distribuição geográfica para esse nome.")
        else:
            grafico_geo = px.bar(
                tabela.head(15), x="Frequência", y="Localidade", orientation="h",
                title=f"Ocorrências de {local_nome.title()} por {abrangencia.lower()}",
            )
            grafico_geo.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(grafico_geo, use_container_width=True)
            st.dataframe(tabela, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()

