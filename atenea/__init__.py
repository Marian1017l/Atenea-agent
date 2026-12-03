"""
ATENEA integrada
================
Asistente de orientación académica del Instituto Universitario Horizonte (caso ficticio).
Reúne en un solo sistema lo construido y medido en los módulos 01 a 07 del curso
«Modelos de lenguaje e IA generativa» (Universidad de Caldas).

Uso básico:
    import atenea
    atenea.cargar()                                   # carga los modelos (un par de minutos)
    r = atenea.preguntar("¿Cuántos días tengo para homologar?")

    correo = atenea.preguntar("Redacta un correo a secretaria@horizonte.example con el asunto: Consulta")
    atenea.decidir(correo, True)                      # la persona aprueba (True) o rechaza (False)

Paquete:
    configuracion.py  valores y de qué módulo viene cada decisión
    documentos.py     los 12 documentos del Instituto
    conocimiento.py   búsqueda híbrida con filtro de estado (M03) y recuperador de LangChain (M07)
    modelo.py         instrucciones y llamada al modelo (M01, M02, M03)
    seguridad.py      filtros antes y después del modelo (M05)
    herramientas.py   calculadora y borrador de correo con contratos Pydantic (M06, M07)
    grafo.py          el grafo de LangGraph con aprobación humana (M06, M07)
    presentacion.py   salida legible para la demostración
"""
from . import conocimiento, modelo
from .grafo import GRAFO, TRAZA, atender, exportar_mermaid, puntos_de_control, reanudar
from .herramientas import calcular_expresion


def cargar():
    """Carga los índices de búsqueda y el modelo de lenguaje. Se llama una sola vez."""
    import warnings
    warnings.filterwarnings("ignore")
    conocimiento.cargar()
    modelo.cargar()
    from .configuracion import MODELO
    print(f"ATENEA lista: {len(conocimiento.FRAGMENTOS)} fragmentos de 12 documentos, modelo {MODELO}.")


def preguntar(mensaje):
    """Para la demostración: atiende el mensaje y lo muestra de forma legible."""
    from .presentacion import mostrar
    resultado = atender(mensaje, politica="preguntar")
    mostrar(resultado, mensaje)
    return resultado


def decidir(resultado, aprueba):
    """Para la demostración: la persona aprueba o rechaza la acción pendiente."""
    from .presentacion import mostrar
    final = reanudar(resultado["id"], aprueba)
    mostrar(final, f"(decisión humana: {'aprobar' if aprueba else 'rechazar'})")
    return final
