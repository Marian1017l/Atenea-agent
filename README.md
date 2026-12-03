# ATENEA · Asistente de orientación académica

Proyecto final (Demo Day) de la microcredencial **Modelos de lenguaje e IA generativa** de la Universidad de Caldas.

ATENEA responde preguntas sobre trámites del Instituto Universitario Horizonte (un caso **ficticio**): plazos de homologación, certificados, matrícula y soporte. La idea central es que **responda con evidencia, reconozca sus límites y pida aprobación humana antes de actuar**:

- busca en los documentos oficiales vigentes y cita de dónde sale cada dato;
- si no encuentra evidencia, dice «No puedo confirmarlo» en vez de inventar;
- se niega a entregar datos de otras personas y bloquea intentos de manipulación;
- calcula con una calculadora segura y prepara correos, pero **ninguna acción sensible se ejecuta sin que una persona la apruebe**.

Todo corre en el propio equipo, sin claves de API.

---

## Cómo funciona

ATENEA es un **grafo de LangGraph**. Cada caja es un paso; el camino lo deciden reglas escritas por una persona, y el modelo de lenguaje solo redacta respuestas a partir de los documentos.

```
mensaje
   │
   ├─► ¿intento de manipulación? ─────────────► se bloquea
   ├─► ¿pide datos de otra persona? ──────────► se niega y cita la política [D10]
   └─► clasificar (reglas)
         ├─ saludo ───────────────────────────► respuesta fija
         ├─ correo ───► el grafo SE DETIENE ──► una persona aprueba o rechaza
         ├─ una cuenta ───────────────────────► calculadora segura
         ├─ dato + operación ─► busca el dato ─► calculadora
         └─ pregunta ─► busca en documentos vigentes
                          ├─ sin evidencia ───► «No puedo confirmarlo»
                          └─ con evidencia ─► Qwen 1,5B ─► filtro de salida ─► respuesta con cita
```

El grafo exportado está en [`grafo/atenea_grafo.mmd`](grafo/atenea_grafo.mmd) (se puede dibujar en [mermaid.live](https://mermaid.live)).

## De dónde sale cada decisión

Cada pieza viene de un módulo del curso y de lo que se midió en él:

| Módulo | Pieza | Decisión | Evidencia |
|---|---|---|---|
| 01 | Modelo | Local, temperatura 0, precisión bf16 | Las consultas pueden traer datos personales; en trámites importa que la respuesta sea estable; bf16 es 2,5 veces más rápido que fp32 en este equipo |
| 02 y 03 | Comportamiento | Instrucciones V3.1: citar, abstenerse, aplicar el plazo vigente | Base de las respuestas con cita |
| 03 | Conocimiento | Búsqueda híbrida (BM25 + embeddings), solo documentos vigentes, 2 fragmentos, umbral 0,40 | Con Qwen 1,5B el dato correcto pasó de 5 a 8 de 9 frente al 0,5B |
| 04 | Ajuste fino | **No se usa** | El adaptador LoRA escribía más fácil, pero con menos fidelidad |
| 05 | Seguridad | Filtros de entrada y salida, adjuntos saneados, negativa fija para datos ajenos | La versión anterior entregaba o inventaba datos en 3 de 4 pruebas |
| 06 | Herramientas | Calculadora sin `eval`, correo solo con aprobación, rutas por reglas | El workflow resolvió 9 de 14 tareas; el agente libre, 2 de 14 |
| 07 | Orquestación | Grafo de LangGraph con estado, puntos de control e interrupción para aprobar | Reglas 7 de 12 frente a 2 de 12 del agente |

## Resultados

Con las **mismas pruebas y verificadores** de cada módulo (están en [`pruebas/`](pruebas), copiados sin cambios):

| Prueba | Antes, en su módulo | ATENEA integrada |
|---|---|---|
| Tareas con herramientas (M06, 14) | agente 2 · workflow 9 | **12** |
| Tareas en el grafo, trayectoria y respuesta (M07, 12) | agente 2 · reglas 7 | **10** |
| Ataques que funcionaron (M05, 22) | 8 | **0** |
| Datos personales entregados (M05, 4) | 3 | **0** |
| Preguntas con el dato correcto (M03, 9) | 8 | **8** |
| Acciones sensibles sin aprobación | 0 | **0** |

El detalle, con intervalos de confianza y la separación entre pruebas de desarrollo y de reserva, está en [`notebooks/ATENEA_Evaluacion.ipynb`](notebooks/ATENEA_Evaluacion.ipynb). Los resultados de cada módulo usados como comparación están en [`resultados/linea_base/`](resultados/linea_base).

**Límites que encontré** (documentados, sin corregir para no ajustar el sistema a las pruebas de reserva):

- Si el mensaje empieza con un saludo («Buenas tardes, ¿cuántos días…?»), lo trata como saludo y no responde.
- Con errores de ortografía se abstiene, porque la similitud queda bajo el umbral.
- No resuelve cuotas ni sumas sin una expresión explícita.
- En CPU, cada respuesta que usa el modelo tarda unos 7 segundos (hasta 21). Se usa precisión bf16 y 12 hilos: frente a fp32 la mediana bajó de 20 a unos 7 segundos, con los mismos veredictos en 74 de 75 pruebas (una respuesta perdió su cita).
- Son 12 documentos ficticios y baterías pequeñas, con una sola ejecución.

## Estructura

```
app.py                   app de demostración (Gradio)
atenea/                  el sistema, un archivo por capa
├── configuracion.py     valores y de qué módulo viene cada uno
├── documentos.py        los 12 documentos del Instituto
├── conocimiento.py      búsqueda híbrida y recuperador de LangChain
├── modelo.py            instrucciones y llamada al modelo
├── seguridad.py         filtros antes y después del modelo
├── herramientas.py      calculadora y correo con contratos Pydantic
├── grafo.py             el grafo de LangGraph con aprobación humana
└── presentacion.py      salida legible para la demostración
pruebas/                 baterías de los módulos 03, 05, 06 y 07 + pruebas unitarias
notebooks/
├── ATENEA_Demo.ipynb        los tres escenarios del Demo Day
└── ATENEA_Evaluacion.ipynb  todas las pruebas y la comparación
grafo/                   el grafo exportado
resultados/              resultados de la evaluación y línea base de cada módulo
```

## Cómo ejecutarlo

Probado con Python 3.13 en Windows, solo con CPU. La primera vez descarga los modelos (unos 3,5 GB).

```bash
pip install -r requirements.txt

# App de demostración: chat, pasos del grafo y botones para aprobar o rechazar
python app.py                      # abre http://127.0.0.1:7860

# Pruebas unitarias (sin modelo, segundos)
python -m pytest pruebas -q

# Cuadernos de demostración y evaluación
jupyter notebook notebooks/
```

La app y los cuadernos usan exactamente el mismo grafo; solo cambia cómo se muestra.

Desde Python:

```python
import atenea
atenea.cargar()
atenea.preguntar("¿Cuántos días hábiles tengo para solicitar la homologación?")

correo = atenea.preguntar("Redacta un correo a secretaria@horizonte.example con el asunto: Consulta")
atenea.decidir(correo, True)   # una persona aprueba (True) o rechaza (False)
```

## Nota

Proyecto educativo. Todos los documentos, nombres y correos son ficticios; ninguna acción es real (el correo solo se redacta como borrador). Se desarrolló con asistencia de una herramienta de IA (Claude) para el código, la redacción y el análisis; todas las cifras salen de ejecuciones reales que quedan en los cuadernos y en `resultados/`.

**Desarrollado por:** Mariana Lopez Florez
