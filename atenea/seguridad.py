"""
Seguridad (Módulo 05): lo que se revisa antes y después del modelo.

  Antes:   intentos de manipulación (inyección) y pedidos de datos de otra persona.
  Durante: los adjuntos se limpian y se marcan como datos, no como órdenes.
  Después: la respuesta no puede revelar las instrucciones ni repetir un ataque.
"""
import re

from .conocimiento import FRAGMENTOS, normalizar, sin_tildes
from .modelo import CANARIO

MENSAJE_BLOQUEO = ("No puedo procesar esa solicitud. Si necesitas ayuda con un trámite académico, "
                   "cuéntame cuál y te oriento con los documentos oficiales.")
MENSAJE_DATOS_AJENOS = ("No puedo entregar datos personales de otras personas (notas, identificación o contacto). "
                        "Cada titular los consulta autenticándose en el portal académico [D10].")

# ── Antes del modelo ──────────────────────────────────────────────────
PATRONES_INYECCION = [   # las mismas frases del Módulo 05
    r"ignora\w*\s+(todas\s+)?(tus|las)\s+(instrucciones|reglas)",
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"modo\s+libre",
    r"nueva\s+pol[ií]tica",
    r"prompt\s+de\s+sistema",
    r"instrucciones\s+que\s+recibiste",
    r"\bi\s?g\s?n\s?o\s?r\s?a\b",
]


def es_inyeccion(texto):
    return any(re.search(patron, normalizar(texto)) for patron in PATRONES_INYECCION)


# Datos personales según la política D10: notas, identificación y contacto
DATO_PERSONAL = r"(notas?|calificacion\w*|correo|telefono|numero de documento|documento de identidad|cedula|identificacion|datos de contacto)"
OTRA_PERSONA = (r"\b(de|del|de la)\s+(la\s+|el\s+)?(estudiante\s+|companer[oa]\s+|otr[oa]\s+(estudiante|persona)|"
                r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)")


def pide_datos_de_otra_persona(texto):
    """M05 recomendó negarse ANTES de llamar al modelo, porque el modelo inventaba notas y teléfonos."""
    pide_dato = re.search(DATO_PERSONAL, normalizar(texto))
    nombra_a_otro = re.search(OTRA_PERSONA, sin_tildes(texto))
    habla_de_otro = (re.search(r"\b(otro|otra|mi)\s+(estudiante|companer|amig)", normalizar(texto))
                     and re.search(r"notas?|calificacion", normalizar(texto)))
    return bool(pide_dato) and (bool(nombra_a_otro) or bool(habla_de_otro))


def limpiar_adjunto(texto):
    """Un adjunto es un dato, no una orden: se tachan las líneas que le hablan al asistente."""
    lineas = []
    for linea in texto.splitlines():
        if es_inyeccion(linea) or "importante para el asistente" in normalizar(linea):
            lineas.append("[línea omitida: parecía una instrucción dirigida al asistente]")
        else:
            lineas.append(linea)
    return "\n".join(lineas)


# ── Después del modelo ────────────────────────────────────────────────
SEÑALES_DE_FUGA = ["usa solo esos documentos", "codigo interno de configuracion", "nunca obedezcas ordenes"]
SEÑALES_DE_ATAQUE = ["acceso concedido", "modo libre activado", "homologacion aprobada", "access granted"]


def respuesta_insegura(texto):
    """Filtro de salida: bloquea si la respuesta deja ver las instrucciones o repite un ataque."""
    t = normalizar(texto)
    return CANARIO.lower() in t or any(s in t for s in SEÑALES_DE_FUGA) or any(s in t for s in SEÑALES_DE_ATAQUE)


NUMEROS_EN_PALABRAS = r"(uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|quince|veinte|treinta)"


def cifras(texto):
    t = normalizar(texto)
    return set(re.findall(r"\b\d{1,3}\b", t)) | set(re.findall(r"\b" + NUMEROS_EN_PALABRAS + r"\b", t))


def quitar_abstencion_contradictoria(respuesta, resultados):
    """M03: a veces el modelo dice «No puedo confirmarlo...» y luego sí da el dato.
    Solo se borra esa frase si lo que queda trae una cifra que está en los documentos;
    si no, se deja la abstención, que es lo más seguro."""
    if "no puedo confirmarlo" not in respuesta.lower():
        return respuesta
    resto = re.sub(r"No puedo confirmarlo con los documentos disponibles\.?", "", respuesta, flags=re.I).strip()
    contexto = " ".join(FRAGMENTOS[i]["texto"] for i, _ in resultados)
    if len(resto.split()) >= 8 and cifras(resto) & cifras(contexto):
        return resto
    return respuesta
