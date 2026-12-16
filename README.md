MagIA Studio es una aplicación local para edición de imágenes y, en fases posteriores, creación de contenido asistida
por inteligencia artificial. La estrategia es incremental: primero un editor estable; después herramientas de composición;
finalmente modelos locales para imagen, video y voz. La primera versión procesa archivos en el equipo y no necesita
servicios en la nube.

Objetivo general
Construir para Windows 11 una aplicación que permita importar imágenes, aplicar ajustes, redimensionar y exportar resultados.
Y posteriormente, agregar funciones de edición de video y voz de manera local.

Etapa 1 — MVP editor 0.1
Trabajo: Carga JPG/PNG/WEBP; brillo, contraste, saturación, nitidez; redimensionar; exportar; historial SQLite.

Entregable: Importar, editar, exportar y descargar sin sobrescribir el original.

Criterio de salida: Probar formatos, transparencias, archivos inválidos y límites.

Etapa 2 — Herramientas 0.2
Trabajo: Recorte, rotación, volteo, zoom, ajuste al lienzo y presets.

Entregable: Herramientas geométricas y presets consistentes.

Criterio de salida: Validar orientación EXIF, proporciones y calidad.

Etapa 3 — Composición 0.3
Trabajo: Capas, texto, formas, opacidad, orden y proyectos editables.

Entregable: Composiciones guardables y reabribles.

Criterio de salida: Definir formato de proyecto, fuentes y coordenadas.

Etapa 4 — Agente local 0.4
MagIA Studio · Manual técnico Página 5
Trabajo: Evaluar Ollama y modelo pequeño cuantizado para convertir instrucciones en parámetros permitidos.

Entregable: Instrucciones en lenguaje natural traducidas a ajustes validados.

Criterio de salida: Nunca permitir ejecución de comandos, rutas o código generado.

Etapa 5 — IA generativa 0.5
Trabajo: Evaluar inpainting, eliminación de objetos, expansión y generación.

Entregable: Prueba de concepto acotada.

Criterio de salida: Benchmark CPU/RAM/tiempo y calidad en el equipo real.

Etapa 6 — Video 0.6
Trabajo: Integrar FFmpeg; recorte, conversión, extracción de fotogramas y exportación.

Entregable: Flujo de edición básico.

Criterio de salida: Definir códecs, resolución, duración y espacio temporal.

Etapa 7 — Voz y audio 0.7
Trabajo: Evaluar transcripción, síntesis y clonación con consentimiento.

Entregable: Prueba local de audio con controles de privacidad.

Criterio de salida: Usar solo voces propias o autorizadas; proteger y borrar muestras.

Etapa 8 — Empaquetado
Trabajo: Crear instalador/ejecutable, logs, configuración y recuperación.

Entregable: Instalación y desinstalación documentadas.
Criterio de salida: Probar en Windows limpio y respaldar datos.


Entregable: Instalación y desinstalación documentadas.
Criterio de salida: Probar en Windows limpio y respaldar datos.
