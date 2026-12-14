import os
import time
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

load_dotenv()

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")

app = FastAPI(
    title="Poli Chatbot RAG - Ingeniería de Software",
    description="API REST para tutoría académica asistida por RAG",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2",
    model_kwargs={"device": "cpu"}
)

vectorstore = Chroma(
    persist_directory=CHROMA_PERSIST_DIR,
    embedding_function=embeddings,
    collection_name="corpus_ingenieria_software"
)

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    temperature=0.2, 
    timeout=90, max_output_tokens=1024,
    max_retries=1
)

SYSTEM_PROMPT = """Eres un tutor académico universitario especializado en el programa de Ingeniería de Software de la Institución Universitaria Politécnico Grancolombiano.

REGLAS ESTRICTAS DE OPERACIÓN:
1. Fundamentación exclusiva (RF-01): Responde ÚNICAMENTE utilizando la información proporcionada en el CONTEXTO ACADÉMICO adjunto.
2. Trazabilidad de fuentes (RF-02): Utiliza exclusivamente los fragmentos entregados, pero no agregues listas de bibliografía ni secciones de fuentes consultadas al final de tu texto, ya que la interfaz las presenta automáticamente.
3. Contención fuera de dominio (RF-03): Si la consulta no está relacionada con la carrera o el contexto recuperado no contiene información suficiente para responder, abstente de inventar o especular. Responde amablemente: "No dispongo de respaldo documental en el material oficial indexado del programa para responder a esta consulta."
4. Guía pedagógica progresiva (RF-04): Explica los conceptos paso a paso de manera didáctica para fomentar el razonamiento del estudiante. No entregues soluciones completas listas para copiar ante ejercicios o talleres evaluativos; ofrece pistas, estructura lógica y ejemplos conceptuales.
"""

class ConsultaRequest(BaseModel):
    pregunta: str

class FuenteCitada(BaseModel):
    asignatura: str
    fuente: str

class ConsultaResponse(BaseModel):
    respuesta: str
    fuentes: list[FuenteCitada]
    tiempo_respuesta_seg: float

def extraer_texto_respuesta(contenido) -> str:
    if isinstance(contenido, str):
        return contenido
    if isinstance(contenido, list):
        partes = []
        for bloque in contenido:
            if isinstance(bloque, dict) and "text" in bloque:
                partes.append(bloque["text"])
            elif isinstance(bloque, str):
                partes.append(bloque)
        return "\n".join(partes).strip()
    return str(contenido)

@app.get("/")
def health_check():
    return {"estado": "activo", "servicio": "API Chatbot RAG Ingeniería de Software"}

@app.post("/api/chat", response_model=ConsultaResponse)
def procesar_consulta(request: ConsultaRequest):
    inicio = time.time()
    pregunta = request.pregunta.strip()
    if not pregunta:
        raise HTTPException(status_code=400, detail="La pregunta no puede estar vacía.")

    resultados = vectorstore.similarity_search_with_relevance_scores(pregunta, k=3)
    fragmentos_validos = [doc for doc, score in resultados if score > 0.25]

    if not fragmentos_validos:
        tiempo_total = round(time.time() - inicio, 2)
        return ConsultaResponse(
            respuesta="No dispongo de respaldo documental en el material oficial indexado del programa para responder a esta consulta.",
            fuentes=[],
            tiempo_respuesta_seg=tiempo_total
        )

    contexto_texto = "\n\n---\n\n".join(
        [f"[Asignatura: {doc.metadata.get('asignatura', 'General')} | Archivo: {doc.metadata.get('fuente', 'Desconocido')}]\n{doc.page_content}"
         for doc in fragmentos_validos]
    )

    mensajes = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"CONTEXTO ACADÉMICO:\n{contexto_texto}\n\nPREGUNTA DEL ESTUDIANTE:\n{pregunta}")
    ]

    try:
        respuesta_llm = llm.invoke(mensajes)
        texto_final = extraer_texto_respuesta(respuesta_llm.content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al consultar el modelo LLM: {str(e)}")

    fuentes_unicas = []
    vistos = set()
    for doc in fragmentos_validos:
        clave = (doc.metadata.get("asignatura", "General"), doc.metadata.get("fuente", "Desconocido"))
        if clave not in vistos:
            vistos.add(clave)
            fuentes_unicas.append(FuenteCitada(asignatura=clave[0], fuente=clave[1]))

    tiempo_total = round(time.time() - inicio, 2)
    return ConsultaResponse(
        respuesta=texto_final,
        fuentes=fuentes_unicas,
        tiempo_respuesta_seg=tiempo_total
    )
