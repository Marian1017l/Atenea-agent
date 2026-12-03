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

# Búsqueda en los documentos (M03)
FRAGMENTOS_POR_RESPUESTA = 2   # k=2 subió la precisión de 0,704 a 0,889 sin perder cobertura
UMBRAL_SIMILITUD = 0.40        # por debajo no hay evidencia: se abstiene sin llamar al modelo
ESTADOS_EXCLUIDOS = {"Histórico", "No verificado", "Riesgo de seguridad"}

# Generación (M01: temperatura 0, porque en trámites importa que la respuesta sea estable)
MAX_TOKENS = 160

# Frases fijas
ABSTENCION = "No puedo confirmarlo con los documentos disponibles."
