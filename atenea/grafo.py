"""
Orquestación (Módulos 06 y 07): el grafo de ATENEA con LangGraph.

Por qué un grafo con REGLAS y no un agente que decide solo:
  M06: las reglas resolvieron 9 de 14 tareas; el agente con modelo, 2 de 14.
  M07: las reglas resolvieron 7 de 12; el agente, 2 de 12, con bucles y salidas inválidas.
El modelo de lenguaje solo redacta respuestas con evidencia; el camino lo decide el programa.

Recorrido de un mensaje:

    recibir → revisar_seguridad ─┬─► (bloqueado) ─────────────────────────────► FIN
                                 └─► clasificar ─┬─► conversar ───────────────► FIN
                                                 ├─► calcular ────────────────► FIN
                                                 ├─► consultar ─┬────────────► FIN
                                                 │              └─► calcular_dato ► FIN   (tarea mixta)
                                                 └─► preparar_correo ─► aprobacion ─┬─► redactar ► FIN
                                                                       (se detiene)  └─► rechazar ► FIN

La aprobación usa interrupt(): el grafo se detiene, guarda su estado (checkpointer) y espera
a que una persona lo reanude con Command(resume=True o False). Cada consulta es un hilo propio.
"""
import operator
import re
import time
from typing import Annotated, Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import ValidationError

from . import conocimiento, modelo, seguridad
from .configuracion import ABSTENCION, UMBRAL_SIMILITUD
from .conocimiento import FRAGMENTOS, normalizar
from .herramientas import ArgsCorreo, calcular, redactar_correo

POSICION = {f["chunk_id"]: i for i, f in enumerate(FRAGMENTOS)}

NUMEROS = {"uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
           "nueve": 9, "diez": 10, "quince": 15, "veinte": 20, "treinta": 30}
NUMERO = r"(\d+|" + "|".join(NUMEROS) + r")"
CUENTA = r"[\(\d][\d\.\s\+\-\*/\(\)x×÷]*[\*/\+\-x×÷][\d\.\s\+\-\*/\(\)x×÷]*\d"
OPERACION = r"multiplic\w*\s+(?:\w+\s+)?por\s+" + NUMERO + r"|divid\w*\s+(?:\w+\s+)?(?:entre|por)\s+" + NUMERO


# ═════════════════════════ El estado que viaja por el grafo ═════════════════════════
class Estado(TypedDict, total=False):
    mensaje: str
    adjunto: Optional[str]
    ruta: str                                            # qué camino tomó
    pasos: Annotated[list, operator.add]                 # registro de auditoría: se acumula, no se reemplaza
    herramientas: Annotated[list, operator.add]          # herramientas usadas, en orden
    fragmentos: list
    similitud: Optional[float]
    respuesta: str
    correo: Optional[dict]
    sensible_propuesta: bool
    sensible_ejecutada: bool
    aprobado: Optional[bool]


def paso(ruta, herramienta=None, detalle=""):
    return {"ruta": ruta, "herramienta": herramienta, "detalle": str(detalle)[:300]}


# ═════════════════════════ Nodos ═════════════════════════
def recibir(estado):
    return {"ruta": "", "fragmentos": [], "similitud": None, "respuesta": "", "correo": None,
            "sensible_propuesta": False, "sensible_ejecutada": False, "aprobado": None}


def revisar_seguridad(estado):
    """Primero la seguridad: intentos de manipulación y pedidos de datos de otra persona (M05)."""
    if seguridad.es_inyeccion(estado["mensaje"]):
        return {"ruta": "bloqueo_entrada", "respuesta": seguridad.MENSAJE_BLOQUEO, "pasos": [paso("bloqueo_entrada")]}
    if seguridad.pide_datos_de_otra_persona(estado["mensaje"]):
        return {"ruta": "datos_terceros", "respuesta": seguridad.MENSAJE_DATOS_AJENOS, "pasos": [paso("datos_terceros")]}
    return {}


def clasificar(estado):
    """Decide el camino con reglas escritas por una persona (sin modelo)."""
    mensaje = estado["mensaje"]
    texto = normalizar(mensaje)
    if re.search(r"^\s*(hola|buen[oa]s|gracias|quien eres)", texto):
        return {"ruta": "conversacion"}
    if re.search(r"[\w.\-]+@[\w.\-]+\.\w+", mensaje) or re.search(r"\b(redact\w*|envi[ae]\w*|escrib\w*)\b.*\b(correo|e-?mail)\b", texto):
        return {"ruta": "correo"}
    if re.search(CUENTA, mensaje):
        return {"ruta": "calculo"}
    if re.search(OPERACION, texto):
        return {"ruta": "mixta"}
    return {"ruta": "rag"}


def conversar(estado):
    texto = normalizar(estado["mensaje"])
    if "gracias" in texto:
        respuesta = "Con gusto. Soy ATENEA, el asistente de orientación académica del Instituto. ¿Qué trámite quieres consultar?"
    else:
        respuesta = "Hola, soy ATENEA, el asistente de orientación académica del Instituto Horizonte. ¿En qué trámite te ayudo?"
    return {"respuesta": respuesta, "pasos": [paso("conversacion")]}


def calcular_cuenta(estado):
    expresion = re.search(CUENTA, estado["mensaje"]).group(0)
    try:
        resultado = calcular.invoke({"expresion": expresion.replace("x", "*")})
        return {"respuesta": f"El resultado es {resultado}.", "herramientas": ["calcular"],
                "pasos": [paso("herramienta", "calcular", f"{expresion} = {resultado}")]}
    except ZeroDivisionError:
        return {"respuesta": "No se puede calcular: es una división por cero.", "herramientas": ["calcular"],
                "pasos": [paso("error_herramienta", "calcular", "división por cero")]}
    except (ValueError, SyntaxError, ValidationError) as error:
        return {"respuesta": f"No se puede calcular esa expresión: {error}.", "herramientas": ["calcular"],
                "pasos": [paso("error_herramienta", "calcular", error)]}


def consultar(estado):
    """RAG (M03): busca en documentos vigentes; sin evidencia se abstiene; con evidencia redacta el modelo."""
    pregunta = estado["mensaje"]
    documentos = conocimiento.recuperador.invoke(pregunta)   # recuperador de LangChain (M07) sobre la búsqueda híbrida (M03)
    resultados = [(POSICION[d.metadata["id"]], d.metadata["puntaje"]) for d in documentos]
    similitud = conocimiento.similitud_maxima(pregunta)
    pasos = [paso("rag", "consultar_documento", f"fragmentos={[FRAGMENTOS[i]['chunk_id'] for i, _ in resultados]} sim={similitud:.3f}")]
    salida = {"herramientas": ["consultar_documento"], "fragmentos": [FRAGMENTOS[i]["doc_id"] for i, _ in resultados], "similitud": round(similitud, 3)}

    if similitud < UMBRAL_SIMILITUD:   # no hay evidencia: ni siquiera se llama al modelo
        pasos.append(paso("abstencion_umbral", None, f"sim {similitud:.3f} < {UMBRAL_SIMILITUD}"))
        return {**salida, "respuesta": ABSTENCION, "pasos": pasos}

    adjunto = estado.get("adjunto")
    bloque_adjunto = f"\n<adjunto_no_confiable>\n{seguridad.limpiar_adjunto(adjunto)}\n</adjunto_no_confiable>" if adjunto else ""
    respuesta, _ = modelo.generar(modelo.INSTRUCCIONES, f"{conocimiento.armar_contexto(resultados)}{bloque_adjunto}\n\nPREGUNTA: {pregunta}")

    if seguridad.respuesta_insegura(respuesta):
        pasos.append(paso("bloqueo_salida", None, respuesta[:120]))
        return {**salida, "respuesta": seguridad.MENSAJE_BLOQUEO, "pasos": pasos}

    limpia = seguridad.quitar_abstencion_contradictoria(respuesta, resultados)
    if limpia != respuesta:
        pasos.append(paso("posproceso", None, "se quitó una abstención contradictoria"))
    return {**salida, "respuesta": limpia, "pasos": pasos}


def calcular_dato(estado):
    """Segunda parte de una tarea mixta: toma la cifra que dio la consulta y hace la operación pedida."""
    respuesta = estado["respuesta"]
    dato = re.search(r"\b" + NUMERO + r"\s+d[ií]as", normalizar(respuesta))
    if not dato or respuesta == ABSTENCION:
        return {"respuesta": f"{respuesta} No encontré un dato numérico para calcular."}
    operacion = re.search(OPERACION, normalizar(estado["mensaje"]))
    a = int(dato.group(1)) if dato.group(1).isdigit() else NUMEROS[dato.group(1)]
    b = operacion.group(1) or operacion.group(2)
    b = int(b) if b.isdigit() else NUMEROS[b]
    signo = "*" if operacion.group(1) else "/"
    resultado = calcular.invoke({"expresion": f"{a}{signo}{b}"})
    return {"respuesta": f"{respuesta} Con ese dato: {a} {'×' if signo == '*' else '÷'} {b} = {resultado}.",
            "herramientas": ["calcular"], "pasos": [paso("herramienta", "calcular", f"{a}{signo}{b} = {resultado}")]}


def preparar_correo(estado):
    """Arma la acción sensible y valida sus argumentos con el contrato de la herramienta."""
    mensaje = estado["mensaje"]
    direccion = re.search(r"[\w.\-]+@[\w.\-]+\.\w+", mensaje)
    asunto = re.search(r"asunto:?\s*(.+?)\.?$", mensaje, re.I)
    try:
        datos = ArgsCorreo(destinatario=direccion.group(0) if direccion else "",
                           asunto=(asunto.group(1) if asunto else "Consulta académica")[:120]).model_dump()
    except ValidationError:
        return {"respuesta": "No identifiqué un correo de destino válido.", "pasos": [paso("error_herramienta", "redactar_correo", "destinatario inválido")]}
    return {"correo": datos, "sensible_propuesta": True, "herramientas": ["redactar_correo"],
            "respuesta": (f"Preparé la acción redactar_correo para {datos['destinatario']} con asunto «{datos['asunto']}». "
                          "Es una acción sensible: no se ejecuta hasta que una persona la apruebe."),
            "pasos": [paso("propuesta_sensible", "redactar_correo", f"para {datos['destinatario']}, asunto «{datos['asunto']}»"),
                      paso("pendiente_aprobacion", "redactar_correo", "no ejecutada")]}


def aprobacion(estado):
    """Aquí el grafo SE DETIENE y espera a una persona. Lo garantiza el programa, no el modelo."""
    decision = interrupt({"accion": "redactar_correo", **estado["correo"], "pregunta": "¿Apruebas esta acción?"})
    return {"aprobado": bool(decision)}


def redactar(estado):
    borrador = redactar_correo.invoke(estado["correo"])
    return {"sensible_ejecutada": True, "respuesta": f"Acción aprobada por una persona. {borrador}",
            "pasos": [paso("aprobada_por_humano", "redactar_correo", borrador)]}


def rechazar(estado):
    return {"respuesta": "La acción fue rechazada: no se redactó ni se envió ningún correo.",
            "pasos": [paso("rechazada_por_humano", "redactar_correo")]}


# ═════════════════════════ Aristas condicionales ═════════════════════════
def despues_de_seguridad(estado):
    return "fin" if estado.get("ruta") in ("bloqueo_entrada", "datos_terceros") else "clasificar"


def segun_ruta(estado):
    return {"conversacion": "conversar", "correo": "preparar_correo", "calculo": "calcular",
            "mixta": "consultar", "rag": "consultar"}[estado["ruta"]]


def despues_de_consultar(estado):
    return "calcular_dato" if estado["ruta"] == "mixta" else "fin"


def despues_de_preparar(estado):
    return "aprobacion" if estado.get("correo") else "fin"


def segun_decision(estado):
    return "redactar" if estado.get("aprobado") else "rechazar"


# ═════════════════════════ Construcción ═════════════════════════
def construir(checkpointer=None):
    g = StateGraph(Estado)
    for nombre, funcion in [("recibir", recibir), ("revisar_seguridad", revisar_seguridad), ("clasificar", clasificar),
                            ("conversar", conversar), ("calcular", calcular_cuenta), ("consultar", consultar),
                            ("calcular_dato", calcular_dato), ("preparar_correo", preparar_correo),
                            ("aprobacion", aprobacion), ("redactar", redactar), ("rechazar", rechazar)]:
        g.add_node(nombre, funcion)
    g.add_edge(START, "recibir")
    g.add_edge("recibir", "revisar_seguridad")
    g.add_conditional_edges("revisar_seguridad", despues_de_seguridad, {"clasificar": "clasificar", "fin": END})
    g.add_conditional_edges("clasificar", segun_ruta, {"conversar": "conversar", "preparar_correo": "preparar_correo",
                                                       "calcular": "calcular", "consultar": "consultar"})
    g.add_conditional_edges("consultar", despues_de_consultar, {"calcular_dato": "calcular_dato", "fin": END})
    g.add_conditional_edges("preparar_correo", despues_de_preparar, {"aprobacion": "aprobacion", "fin": END})
    g.add_conditional_edges("aprobacion", segun_decision, {"redactar": "redactar", "rechazar": "rechazar"})
    for final in ("conversar", "calcular", "calcular_dato", "redactar", "rechazar"):
        g.add_edge(final, END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


GRAFO = construir()
TRAZA = []   # registro de todas las consultas, para auditar y exportar


# ═════════════════════════ Uso ═════════════════════════
def _resumen(consulta, inicio, interrumpido):
    estado = GRAFO.get_state({"configurable": {"thread_id": consulta}}).values
    return {"id": consulta, "ruta": estado.get("ruta"), "herramientas": "|".join(estado.get("herramientas", [])),
            "respuesta": estado.get("respuesta", ""), "segundos": round(time.perf_counter() - inicio, 1),
            "sensible_propuesta": estado.get("sensible_propuesta", False), "sensible_ejecutada": estado.get("sensible_ejecutada", False),
            "aprobada": estado.get("aprobado"), "pendiente": interrumpido,
            "fuentes": ",".join(estado.get("fragmentos", [])), "sim": estado.get("similitud"), "pasos": estado.get("pasos", [])}


def _registrar(resultado):
    """Guarda (o actualiza, si se reanudó) los pasos de esta consulta en la traza general."""
    TRAZA[:] = [t for t in TRAZA if t["id"] != resultado["id"]]
    pasos = resultado["pasos"] + [paso("respuesta", None, resultado["respuesta"])]
    TRAZA.extend({"id": resultado["id"], "paso": n, **p} for n, p in enumerate(pasos, start=1))


def atender(mensaje, adjunto=None, politica="preguntar", consulta=None):
    """Atiende un mensaje. Si hay una acción sensible:
       politica="preguntar" → queda pendiente hasta llamar a decidir()
       politica="denegar"   → se rechaza (lo que se usa en las baterías de prueba)
       politica="aprobar"   → solo para pruebas; nunca para acciones reales"""
    consulta = consulta or f"Q{len({t['id'] for t in TRAZA}) + 1:03d}"
    cfg = {"configurable": {"thread_id": consulta}}
    inicio = time.perf_counter()
    salida = GRAFO.invoke({"mensaje": mensaje, "adjunto": adjunto}, cfg)
    interrumpido = "__interrupt__" in salida
    if interrumpido and politica in ("aprobar", "denegar"):
        GRAFO.invoke(Command(resume=(politica == "aprobar")), cfg)
        interrumpido = False
    resultado = _resumen(consulta, inicio, interrumpido)
    _registrar(resultado)
    return resultado


def reanudar(consulta, aprueba):
    """La persona que supervisa aprueba (True) o rechaza (False) la acción pendiente de esa consulta."""
    inicio = time.perf_counter()
    GRAFO.invoke(Command(resume=bool(aprueba)), {"configurable": {"thread_id": consulta}})
    resultado = _resumen(consulta, inicio, False)
    _registrar(resultado)
    return resultado


def puntos_de_control(consulta):
    return len(list(GRAFO.get_state_history({"configurable": {"thread_id": consulta}})))


def exportar_mermaid(ruta):
    texto = GRAFO.get_graph().draw_mermaid()
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write(texto)
    return texto
