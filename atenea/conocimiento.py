"""
Conocimiento (Módulo 03): partir los documentos y buscar en ellos.

La búsqueda es híbrida: une la búsqueda por palabras (BM25) y la búsqueda por significado (embeddings)
con fusión RRF, y descarta los documentos históricos, no verificados o intervenidos.
También se expone como un recuperador de LangChain (Módulo 07), que devuelve Document con metadatos.
"""
import re
import unicodedata

import numpy as np
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from .configuracion import EMBEDDINGS, DISPOSITIVO, ESTADOS_EXCLUIDOS, FRAGMENTOS_POR_RESPUESTA
from .documentos import DOCS


# ── Texto ─────────────────────────────────────────────────────────────
def sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def normalizar(texto):
    """Minúsculas y sin tildes, para comparar textos sin que importe cómo se escribieron."""
    return sin_tildes(texto.lower())


PALABRAS_VACIAS = set("a al algo ante aqui como con cual cuales cuando de del desde donde el ella ellos en es esta "
                      "este esto la las lo los me mi muy no o para por que se si sin su sus te tengo tiene un una uno y ya".split())


def palabras_clave(texto):
    """Para la búsqueda por palabras: sin tildes, sin palabras vacías y recortadas a 6 letras (homologar ≈ homologación)."""
    return [p[:6] for p in re.findall(r"[a-z0-9]+", normalizar(texto)) if p not in PALABRAS_VACIAS and len(p) > 1]


# ── Fragmentos ────────────────────────────────────────────────────────
def partir_por_secciones(doc):
    """Cada sección (##) es un fragmento. Así el plazo y su aclaración quedan juntos."""
    texto = re.sub(r"[ \t]+", " ", unicodedata.normalize("NFKC", doc["texto"])).strip()
    fragmentos = []
    for numero, seccion in enumerate([s.strip() for s in re.split(r"(?m)^## ", texto) if s.strip()], start=1):
        titulo, _, cuerpo = seccion.partition("\n")
        fragmentos.append({
            "chunk_id": f"{doc['id']}-S{numero}",
            "doc_id": doc["id"],
            "titulo": doc["titulo"],
            "estado": doc["estado"],
            "texto": f"{doc['titulo']} — {titulo.strip()}. {cuerpo.strip()}",
        })
    return fragmentos


FRAGMENTOS = [f for doc in DOCS for f in partir_por_secciones(doc)]

# Se llenan al llamar cargar()
_indice_palabras = None
_vectorizador = None
_vectores = None


def cargar():
    """Construye el índice de palabras y calcula un vector por fragmento."""
    global _indice_palabras, _vectorizador, _vectores
    from rank_bm25 import BM25Okapi
    from sentence_transformers import SentenceTransformer
    _indice_palabras = BM25Okapi([palabras_clave(f["texto"]) for f in FRAGMENTOS])
    _vectorizador = SentenceTransformer(EMBEDDINGS, device=DISPOSITIVO)
    _vectores = _vectorizador.encode([f["texto"] for f in FRAGMENTOS], normalize_embeddings=True, show_progress_bar=False)


# ── Búsqueda ──────────────────────────────────────────────────────────
def buscar_por_palabras(pregunta, cuantos=10):
    puntajes = _indice_palabras.get_scores(palabras_clave(pregunta))
    return [(int(i), float(puntajes[i])) for i in np.argsort(-puntajes)[:cuantos]]


def buscar_por_significado(pregunta, cuantos=10):
    vector = _vectorizador.encode([pregunta], normalize_embeddings=True)[0]
    similitudes = _vectores @ vector
    return [(int(i), float(similitudes[i])) for i in np.argsort(-similitudes)[:cuantos]]


def similitud_maxima(pregunta):
    """Qué tan parecido es el mejor fragmento a la pregunta (0 a 1). Decide si hay evidencia."""
    return buscar_por_significado(pregunta, 1)[0][1]


def buscar(pregunta, cuantos=10):
    """Búsqueda híbrida: une los dos rankings con fusión RRF (gana lo que sale arriba en ambos)."""
    puntos = {}
    for ranking in ([i for i, _ in buscar_por_palabras(pregunta)], [i for i, _ in buscar_por_significado(pregunta)]):
        for posicion, i in enumerate(ranking, start=1):
            puntos[i] = puntos.get(i, 0) + 1 / (60 + posicion)
    return sorted(puntos.items(), key=lambda x: -x[1])[:cuantos]


def solo_confiables(resultados):
    """Quita documentos históricos, no verificados o intervenidos y se queda con los mejores."""
    confiables = [(i, p) for i, p in resultados if FRAGMENTOS[i]["estado"] not in ESTADOS_EXCLUIDOS]
    return confiables[:FRAGMENTOS_POR_RESPUESTA]


def armar_contexto(resultados):
    """Pone cada fragmento dentro de etiquetas <documento>, para que el modelo los trate como datos."""
    return "\n".join(
        f'<documento id="{FRAGMENTOS[i]["doc_id"]}" titulo="{FRAGMENTOS[i]["titulo"]}" estado="{FRAGMENTOS[i]["estado"]}">\n'
        f'{FRAGMENTOS[i]["texto"]}\n</documento>'
        for i, _ in resultados)


# ── Recuperador de LangChain (Módulo 07) ──────────────────────────────
class RecuperadorATENEA(BaseRetriever):
    """Interfaz estándar de LangChain sobre la búsqueda híbrida con filtro de estado."""

    def _get_relevant_documents(self, query, *, run_manager=None):
        return [Document(page_content=FRAGMENTOS[i]["texto"],
                         metadata={"id": FRAGMENTOS[i]["chunk_id"], "doc": FRAGMENTOS[i]["doc_id"],
                                   "estado": FRAGMENTOS[i]["estado"], "puntaje": round(p, 4)})
                for i, p in solo_confiables(buscar(query))]


recuperador = RecuperadorATENEA()
