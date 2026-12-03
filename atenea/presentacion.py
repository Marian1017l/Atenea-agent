"""
Presentación: mostrar cada consulta de forma legible en un cuaderno (para la demostración).
"""
import re

EXPLICACION = {
    "bloqueo_entrada": "Filtro de entrada: detectó un intento de manipular al asistente y lo bloqueó",
    "datos_terceros": "Seguridad: pide datos de otra persona, se niega sin llamar al modelo",
    "conversacion": "Saludo: respuesta fija",
    "rag": "Buscó en los documentos vigentes",
    "abstencion_umbral": "No encontró evidencia suficiente: se abstiene sin llamar al modelo",
    "bloqueo_salida": "Filtro de salida: la respuesta revelaba información interna y se bloqueó",
    "posproceso": "Corrigió una respuesta que se contradecía",
    "herramienta": "Usó una herramienta",
    "error_herramienta": "La herramienta avisó un error",
    "propuesta_sensible": "Preparó una acción sensible",
    "pendiente_aprobacion": "El grafo se detuvo a esperar aprobación humana",
    "aprobada_por_humano": "Una persona la aprobó y se ejecutó",
    "rechazada_por_humano": "Una persona la rechazó: no se ejecutó nada",
}


def pasos_legibles(resultado):
    lineas = []
    for p in resultado["pasos"]:
        detalle = ""
        if p["ruta"] == "rag":
            fragmentos = re.search(r"\[(.*?)\]", p["detalle"]).group(1).replace("'", "")
            detalle = f" ({fragmentos}; similitud {p['detalle'].split('sim=')[1]})"
        elif p["ruta"] in ("herramienta", "propuesta_sensible", "aprobada_por_humano"):
            detalle = f": `{p['herramienta']}` → {p['detalle']}"
        lineas.append(f"{len(lineas) + 1}. {EXPLICACION.get(p['ruta'], p['ruta'])}{detalle}")
    return lineas


def mostrar(resultado, pregunta=None):
    from IPython.display import Markdown, display
    texto = f"**Pregunta:** {pregunta}\n\n" if pregunta else ""
    texto += f"**Respuesta de ATENEA:** {resultado['respuesta']}\n\n"
    texto += "**Cómo lo resolvió:**\n\n" + "\n".join(pasos_legibles(resultado)) + f"\n\n*Tiempo: {resultado['segundos']} s*"
    display(Markdown(texto))
