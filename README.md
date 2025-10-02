<<<<<<< HEAD
Tarea 1 Sist. Distribuidos [Vicente Lagos (Sección 2)]

En la misma carpeta del proyecto se encuentra el script utilizado para depurar y dejar en 10.000 el csv utilizado.
# Descripción de los módulos

- loader: carga el dataset limpio (10.000 preguntas/respuestas) en PostgreSQL.
- traffic: genera tráfico sintético contra la API simulando consultas de usuarios.
- web: servicio principal que expone la API de consultas con FastAPI e integra caché y LLM.
- worker: servicio que procesa tareas asíncronas, llama al LLM, calcula métricas y actualiza el almacenamiento.
- analysis: scripts auxiliares para análisis de resultados de tráfico y métricas.

# Comandos para levantar el sistema

# 1. Clonar repositorio y acceder al proyecto
git clone <url_del_repositorio>
cd TAREASD

# 2. Crear archivo .env con variables necesarias
cp .env.example .env

# 3. Construir imágenes Docker de todos los servicios
docker compose build

# 4. Levantar infraestructura base (Postgres, Redis, RabbitMQ)
docker compose up -d postgres redis rabbitmq

# 5. Cargar el dataset en PostgreSQL mediante el loader
docker compose run --rm loader

# 6. Levantar servicios principales (web y worker)
docker compose up -d web worker

# 7. Generar tráfico sintético (distribución Poisson)
docker compose run --rm traffic python generator_db.py \
  --dist poisson --lam 2 --n 100 --output /app/results/traffic_poisson.csv

# 8. Generar tráfico sintético (distribución Bursty)
docker compose run --rm traffic python generator_db.py \
  --dist bursty --burst_size 20 --pause 5 --n 100 --output /app/results/traffic_bursty.csv

# 9. Analizar resultados de tráfico (Script ideado e implementado para obtener gráfico de los resultados [SIN UTILIZAR])
docker compose run --rm analysis python analyze_results.py

=======
# Tarea1SistDist
Tarea 1 Sistemas Distribuidos
>>>>>>> 8f2299f2a5f6b52576885b4d70b69e32f166c0fd
