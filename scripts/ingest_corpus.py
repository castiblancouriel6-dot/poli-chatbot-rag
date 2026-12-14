import os
import re
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

load_dotenv()

CORPUS_RAW_DIR = os.getenv("CORPUS_RAW_DIR", "./corpus_raw")
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")

def limpiar_texto(texto: str) -> str:
    texto = re.sub(r"POLITÉCNICO GRANCOLOMBIANO", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"FACULTAD DE INGENIERÍA, DISEÑO E INNOVACIÓN", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"INFORMACIÓN TÉCNICA.*", "", texto, flags=re.IGNORECASE | re.DOTALL)
    texto = re.sub(r"\n+", "\n", texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    return texto.strip()

def ejecutar_ingesta():
    documentos_totales = []

    for materia in os.listdir(CORPUS_RAW_DIR):
        ruta_materia = os.path.join(CORPUS_RAW_DIR, materia)
        if not os.path.isdir(ruta_materia):
            continue

        nombre_asignatura = materia.replace("_", " ")
        print(f"Procesando asignatura: {nombre_asignatura}...")

        for archivo in os.listdir(ruta_materia):
            if archivo.lower().endswith(".pdf"):
                ruta_pdf = os.path.join(ruta_materia, archivo)
                loader = PyPDFLoader(ruta_pdf)
                paginas = loader.load()

                for pagina in paginas:
                    texto_limpio = limpiar_texto(pagina.page_content)
                    if texto_limpio:
                        pagina.page_content = texto_limpio
                        pagina.metadata["asignatura"] = nombre_asignatura
                        pagina.metadata["fuente"] = archivo
                        documentos_totales.append(pagina)

    if not documentos_totales:
        print("No se encontraron archivos PDF válidos dentro de corpus_raw.")
        return

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", ".", " ", ""]
    )
    fragmentos = splitter.split_documents(documentos_totales)
    print(f"Total de fragmentos generados: {len(fragmentos)}. Vectorizando localmente...")

    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    Chroma.from_documents(
        documents=fragmentos,
        embedding=embeddings,
        persist_directory=CHROMA_PERSIST_DIR,
        collection_name="corpus_ingenieria_software"
    )
    print(f"Indexación completada con éxito en {CHROMA_PERSIST_DIR}.")

if __name__ == "__main__":
    ejecutar_ingesta()
