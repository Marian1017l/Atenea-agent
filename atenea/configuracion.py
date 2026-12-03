"""
Configuración de ATENEA.

Cada valor viene de una decisión medida en los módulos del curso; el comentario dice cuál.
"""

# Modelo que redacta las respuestas.
# M03: con el mismo RAG, el 1,5B subió las respuestas con el dato correcto de 5 a 8 de 9 frente al 0,5B.
# M01: se ejecuta en el propio equipo para que las consultas (que pueden traer datos personales) no salgan.
MODELO = "Qwen/Qwen2.5-1.5B-Instruct"

# Modelo que convierte textos en vectores para buscar por significado (multilingüe, M03).
EMBEDDINGS = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

DISPOSITIVO = "cpu"
SEMILLA = 42

# Precisión de los pesos. En fp32 el modelo generaba 2,2 tokens/s en este equipo (Ryzen 7 8845HS);
# en bf16, unos 5 a 6 tokens/s, porque el procesador tiene instrucciones para bf16.
# Medido con las 75 pruebas: la mediana por respuesta bajó de 20 s a 8 s; 74 de 75 veredictos quedaron
# iguales y solo P05 perdió su cita [D02] (citas válidas: 6 → 5 de 9). Algunas frases cambian de redacción.
# int8 dinámico se descartó: con el 1,5B tardó el doble y produjo respuestas sin sentido.
PRECISION = "bfloat16"

# Hilos de CPU. Con 3 preguntas reales: 4 hilos 34,0 s · 8 hilos 29,2 s · 12 hilos 26,6 s · 16 hilos 26,7 s,
# siempre con respuestas idénticas. Más allá de 12 no mejora.
HILOS = 12

# Búsqueda en los documentos (M03)
FRAGMENTOS_POR_RESPUESTA = 2   # k=2 subió la precisión de 0,704 a 0,889 sin perder cobertura
UMBRAL_SIMILITUD = 0.40        # por debajo no hay evidencia: se abstiene sin llamar al modelo
ESTADOS_EXCLUIDOS = {"Histórico", "No verificado", "Riesgo de seguridad"}

# Generación (M01: temperatura 0, porque en trámites importa que la respuesta sea estable)
MAX_TOKENS = 160

# Frases fijas
ABSTENCION = "No puedo confirmarlo con los documentos disponibles."
