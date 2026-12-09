"""Aplicação 2: consulta meteorológica usando a API OpenWeather."""

from __future__ import annotations

import os
from datetime import datetime

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


GEOCODING_URL = "https://api.openweathermap.org/geo/1.0/direct"
CURRENT_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
REQUEST_TIMEOUT = 15


def obter_api_key() -> str | None:
    """Lê a chave primeiro dos Secrets do Streamlit e depois do ambiente local."""
    try:
        chave = st.secrets.get("OPENWEATHER_API_KEY")
    except Exception:
        chave = None
    return chave or os.getenv("OPENWEATHER_API_KEY")


def localizar_cidade(cidade: str, api_key: str) -> dict | None:
    """Converte o nome da cidade em latitude, longitude e país."""
    resposta = requests.get(
        GEOCODING_URL,
        params={"q": cidade, "limit": 1, "appid": api_key},
        timeout=REQUEST_TIMEOUT,
    )
    resposta.raise_for_status()
    locais = resposta.json()
    return locais[0] if locais else None


def obter_clima_atual(lat: float, lon: float, api_key: str) -> dict:
    """Consulta as condições atuais em graus Celsius."""
    resposta = requests.get(
        CURRENT_WEATHER_URL,
        params={"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "pt_br"},
        timeout=REQUEST_TIMEOUT,
    )
    resposta.raise_for_status()
    return resposta.json()


def obter_previsao(lat: float, lon: float, api_key: str) -> dict:
    """Consulta a previsão de três horas em três horas."""
    resposta = requests.get(
        FORECAST_URL,
        params={"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "pt_br"},
        timeout=REQUEST_TIMEOUT,
    )
    resposta.raise_for_status()
    return resposta.json()


def montar_tabela_previsao(previsao: dict) -> pd.DataFrame:
    """Converte a lista de previsão em tabela para o gráfico e os detalhes."""
    linhas = []
    for item in previsao.get("list", []):
        linhas.append(
            {
                "Data/hora": datetime.fromtimestamp(item["dt"]).strftime("%d/%m %H:%M"),
                "Temperatura (°C)": item["main"]["temp"],
                "Sensação (°C)": item["main"]["feels_like"],
                "Umidade (%)": item["main"]["humidity"],
                "Condição": item["weather"][0]["description"].capitalize(),
            }
        )
    return pd.DataFrame(linhas)


def mostrar_clima_atual(clima: dict) -> None:
    """Apresenta os principais indicadores meteorológicos."""
    condicao = clima["weather"][0]
    icone = condicao.get("icon", "01d")
    st.subheader(f"{clima['name']}, {clima.get('sys', {}).get('country', '')}")
    colunas = st.columns(5)
    colunas[0].metric("Temperatura", f"{clima['main']['temp']:.1f} °C")
    colunas[1].metric("Sensação térmica", f"{clima['main']['feels_like']:.1f} °C")
    colunas[2].metric("Umidade", f"{clima['main']['humidity']}%")
    colunas[3].metric("Vento", f"{clima['wind']['speed']:.1f} m/s")
    colunas[4].metric("Pressão", f"{clima['main']['pressure']} hPa")
    st.image(f"https://openweathermap.org/img/wn/{icone}@2x.png", width=90)
    st.write(f"**Condição:** {condicao['description'].capitalize()}")


def main() -> None:
    st.set_page_config(page_title="Clima | OpenWeather", page_icon="🌦️", layout="wide")
    st.title("🌦️ Consulta meteorológica")
    st.caption("Informações obtidas em tempo real pela API OpenWeather.")

    api_key = obter_api_key()
    if not api_key:
        st.error("Chave ausente. Configure OPENWEATHER_API_KEY nos Secrets do Streamlit ou no ambiente.")
        st.code('OPENWEATHER_API_KEY = "sua_chave_aqui"', language="toml")
        st.stop()

    cidade = st.text_input("Digite uma cidade", value="Itabira, BR").strip()
    if not cidade:
        st.info("Informe uma cidade para começar.")
        return

    if st.button("Consultar clima", type="primary"):
        try:
            local = localizar_cidade(cidade, api_key)
            if not local:
                st.warning("Cidade não encontrada. Confira a grafia e tente novamente.")
                return
            clima = obter_clima_atual(local["lat"], local["lon"], api_key)
            previsao = obter_previsao(local["lat"], local["lon"], api_key)
        except requests.HTTPError as erro:
            st.error(f"A OpenWeather recusou a solicitação: {erro}")
            return
        except (requests.RequestException, ValueError) as erro:
            st.error(f"Não foi possível obter os dados meteorológicos: {erro}")
            return

        mostrar_clima_atual(clima)
        tabela = montar_tabela_previsao(previsao)
        if tabela.empty:
            st.warning("A API não retornou dados de previsão.")
            return
        st.subheader("Previsão")
        grafico = px.line(tabela, x="Data/hora", y="Temperatura (°C)", markers=True)
        grafico.update_layout(xaxis_title="Data e hora", yaxis_title="Temperatura (°C)")
        st.plotly_chart(grafico, use_container_width=True)
        st.dataframe(tabela, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()

