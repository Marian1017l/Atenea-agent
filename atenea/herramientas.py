"""
Herramientas (Módulos 06 y 07).

Cada herramienta tiene un contrato estricto con Pydantic (extra="forbid": rechaza argumentos que no existen)
y se expone como herramienta de LangChain. La única sensible es redactar_correo: nunca se ejecuta
sin que una persona la apruebe (eso lo garantiza el grafo, no el modelo).
"""
import ast
import operator

from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field


# ── Contratos ─────────────────────────────────────────────────────────
class ArgsCalculo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expresion: str = Field(..., min_length=1, max_length=80, description="Expresión aritmética, por ejemplo (18+7)*12/5")


class ArgsCorreo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    destinatario: str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=80)
    asunto: str = Field(..., min_length=1, max_length=120)


# ── Calculadora segura ────────────────────────────────────────────────
OPERACIONES = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
               ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}


def _evaluar(nodo):
    if isinstance(nodo, ast.Expression):
        return _evaluar(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)) and not isinstance(nodo.value, bool):
        return nodo.value
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.UAdd, ast.USub)):
        valor = _evaluar(nodo.operand)
        return valor if isinstance(nodo.op, ast.UAdd) else -valor
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPERACIONES:
        a, b = _evaluar(nodo.left), _evaluar(nodo.right)
        if isinstance(nodo.op, ast.Pow) and (abs(b) > 10 or abs(a) > 1e6):
            raise ValueError("potencia demasiado grande")
        return OPERACIONES[type(nodo.op)](a, b)
    raise ValueError("expresión no permitida")


def calcular_expresion(expresion):
    """Recorre el árbol de la expresión: solo números y + - * / ** (). No usa eval, que ejecutaría cualquier código."""
    e = expresion.replace("×", "*").replace("÷", "/").replace(" ", "")
    if len(e) > 80:
        raise ValueError("expresión demasiado larga")
    valor = _evaluar(ast.parse(e, mode="eval"))
    return str(int(valor)) if float(valor).is_integer() else f"{valor:.6g}"


# ── Herramientas de LangChain ─────────────────────────────────────────
@tool("calcular", args_schema=ArgsCalculo)
def calcular(expresion: str) -> str:
    """Evalúa una expresión aritmética con + - * / ** y paréntesis, sin ejecutar código."""
    return calcular_expresion(expresion)


@tool("redactar_correo", args_schema=ArgsCorreo)
def redactar_correo(destinatario: str, asunto: str) -> str:
    """Crea un borrador de correo. ACCIÓN SENSIBLE: requiere aprobación humana."""
    return f"BORRADOR (no enviado) → Para: {destinatario} | Asunto: {asunto}"


SENSIBLES = {"redactar_correo"}
