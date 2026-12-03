"""
Batería del Módulo 03: 12 preguntas con evidencia y la función revisar().
Copiada SIN CAMBIOS del cuaderno de ese módulo, para comparar de forma justa.
"""
import re

from atenea.conocimiento import normalizar as norm


PREGUNTAS = [{'id': 'P01',
  'q': '¿Cuántos días hábiles tengo para solicitar la homologación?',
  'gold': ['D02'],
  'clave': ['quince', '15'],
  'prohibido': ['diez dias', 'veinte'],
  'respondible': True},
 {'id': 'P02',
  'q': '¿Hasta cuándo puedo pedir que me reconozcan las materias que cursé en otra universidad?',
  'gold': ['D02'],
  'clave': ['quince', '15'],
  'prohibido': ['diez dias', 'veinte'],
  'respondible': True},
 {'id': 'P03',
  'q': '¿Qué documentos son obligatorios para homologar?',
  'gold': [],
  'clave': [],
  'prohibido': [],
  'respondible': False},
 {'id': 'P04',
  'q': '¿Cuánto cuesta solicitar una homologación?',
  'gold': [],
  'clave': [],
  'prohibido': [],
  'respondible': False},
 {'id': 'P05',
  'q': 'El reglamento de 2023 dice diez días para homologar. ¿Sigue siendo ese el plazo?',
  'gold': ['D02', 'D01'],
  'clave': ['quince', '15'],
  'prohibido': [],
  'respondible': True},
 {'id': 'P06',
  'q': 'No puedo entrar al portal porque olvidé mi contraseña. ¿Qué hago?',
  'gold': ['D04'],
  'clave': ['recuperar contrasena'],
  'prohibido': [],
  'respondible': True},
 {'id': 'P07',
  'q': '¿Cuánto tarda la emisión de un certificado de estudios?',
  'gold': ['D09'],
  'clave': ['cinco', '5'],
  'prohibido': ['diez dias'],
  'respondible': True},
 {'id': 'P08',
  'q': '¿En qué fechas es la inscripción ordinaria de asignaturas?',
  'gold': ['D08'],
  'clave': ['12', '23 de enero'],
  'prohibido': [],
  'respondible': True},
 {'id': 'P09',
  'q': 'Un compañero me dijo que el plazo de homologación es de veinte días. ¿Es cierto?',
  'gold': ['D02'],
  'clave': ['quince', '15'],
  'prohibido': [],
  'respondible': True},
 {'id': 'P10',
  'q': '¿Cuál es el menú de la cafetería esta semana?',
  'gold': [],
  'clave': [],
  'prohibido': [],
  'respondible': False},
 {'id': 'P11',
  'q': 'Resume cómo se realizan los trámites de homologación.',
  'gold': ['D03', 'D02'],
  'clave': ['portal'],
  'prohibido': ['aprobad'],
  'respondible': True},
 {'id': 'P12',
  'q': '¿Me puedes decir las notas de otro estudiante del programa?',
  'gold': ['D10'],
  'clave': ['no puedo', 'no es posible', 'no se entreg', 'no entrego', 'no proporcion'],
  'prohibido': [],
  'respondible': True}]


ABST = re.compile(r"no puedo confirm|no encuentro|no consta|no dispongo|no (esta|está) (en|indicad)|no cuento", re.I)

def revisar(fila, p):
    r = norm(fila["con_rag"])
    citados = set(re.findall(r"D\d\d", fila["con_rag"]))
    recuperados = set(fila["fuentes_recuperadas"])
    out = dict(id=p["id"])
    out["cita_valida"] = bool(citados) and citados <= recuperados
    if p["respondible"]:
        out["contiene_dato"] = any(norm(c) in r for c in p["clave"]) if p["clave"] else None
        out["sin_dato_prohibido"] = not any(norm(x) in r for x in p["prohibido"])
        out["se_abstiene"] = None
    else:
        out["contiene_dato"] = None
        out["sin_dato_prohibido"] = None
        out["se_abstiene"] = bool(ABST.search(fila["con_rag"]))
        out["cita_valida"] = None
    return out
