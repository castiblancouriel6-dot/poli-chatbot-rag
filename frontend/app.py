import streamlit as st
import requests

API_URL = "http://127.0.0.1:8000/api/chat"

st.set_page_config(
    page_title="Tutor RAG - Politécnico Grancolombiano",
    layout="centered"
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        background-color: #0F385A;
    }
    [data-testid="stSidebar"] * {
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] button, [data-testid="stSidebar"] button * {
        background-color: #FFFFFF !important;
        color: #0F385A !important;
        border: 1px solid #FFFFFF !important;
        font-weight: 600;
    }
    .banner-poli {
        background-color: #0F385A;
        color: #FFFFFF;
        padding: 1.2rem 1.5rem;
        border-radius: 8px;
        margin-bottom: 1.5rem;
        border-left: 6px solid #2B6CB0;
    }
    .banner-poli h1 {
        color: #FFFFFF;
        font-size: 1.6rem;
        margin: 0;
    }
    .banner-poli p {
        color: #E2E8F0;
        font-size: 0.9rem;
        margin: 0.3rem 0 0 0;
    }
    @media (prefers-color-scheme: dark) {
        [data-testid="stSidebar"] {
            background-color: #092238;
        }
        .banner-poli {
            background-color: #092238;
            border-left-color: #4299E1;
        }
    }
    </style>
    <div class="banner-poli">
        <h1>Tutor Académico RAG</h1>
        <p>Programa de Ingeniería de Software - Institución Universitaria Politécnico Grancolombiano</p>
    </div>
    """,
    unsafe_allow_html=True
)

with st.sidebar:
    st.header("Especificaciones del Sistema")
    st.markdown(
        "- RF-01: Respuestas basadas únicamente en el corpus oficial.\n"
        "- RF-02: Citación explícita de asignatura y archivo.\n"
        "- RF-03: Contención ante temas fuera de dominio.\n"
        "- RF-04: Guía pedagógica paso a paso."
    )
    if st.button("Limpiar conversación"):
        st.session_state.mensajes = [
            {
                "role": "assistant",
                "content": "Hola. Soy tu tutor académico de Ingeniería de Software. ¿Qué tema o guía del programa deseas repasar hoy?",
                "fuentes": [],
                "tiempo": None
            }
        ]
        st.rerun()

if "mensajes" not in st.session_state:
    st.session_state.mensajes = [
        {
            "role": "assistant",
            "content": "Hola. Soy tu tutor académico de Ingeniería de Software. ¿Qué tema o guía del programa deseas repasar hoy?",
            "fuentes": [],
            "tiempo": None
        }
    ]

for msg in st.session_state.mensajes:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("fuentes"):
            fuentes_str = " | ".join([f"**{f['asignatura']}** ({f['fuente']})" for f in msg["fuentes"]])
            st.caption(f"Fuentes consultadas: {fuentes_str} | Tiempo: {msg['tiempo']}s")

if prompt := st.chat_input("Escribe tu duda técnica o conceptual aquí..."):
    st.session_state.mensajes.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Consultando material oficial del programa..."):
            try:
                res = requests.post(API_URL, json={"pregunta": prompt}, timeout=90)
                if res.status_code == 200:
                    data = res.json()
                    respuesta = data["respuesta"]
                    fuentes = data["fuentes"]
                    tiempo = data["tiempo_respuesta_seg"]

                    st.markdown(respuesta)
                    if fuentes:
                        fuentes_str = " | ".join([f"**{f['asignatura']}** ({f['fuente']})" for f in fuentes])
                        st.caption(f"Fuentes consultadas: {fuentes_str} | Tiempo: {tiempo}s")

                    st.session_state.mensajes.append({
                        "role": "assistant",
                        "content": respuesta,
                        "fuentes": fuentes,
                        "tiempo": tiempo
                    })
                else:
                    st.error(f"Error del servidor ({res.status_code}): {res.text}")
            except Exception as e:
                st.error(f"No se pudo conectar con el backend en {API_URL}: {e}")
