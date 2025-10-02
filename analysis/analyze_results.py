import os
import redis
import psycopg2
import pandas as pd
import matplotlib.pyplot as plt


REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
POSTGRES_DSN = os.getenv("POSTGRES_DSN", "postgresql://postgres:example@localhost:5432/appdb")
RESULTS_FILE = os.getenv("RESULTS_FILE", "results/test_small.csv")



def get_cache_stats():
    """Obtiene hits/misses desde Redis"""
    r = redis.from_url(REDIS_URL)
    hits = int(r.get("cache:hits") or 0)
    misses = int(r.get("cache:misses") or 0)
    return hits, misses

def get_db_stats():
    """Cuenta cuántas respuestas ya tienen score en Postgres"""
    conn = psycopg2.connect(POSTGRES_DSN)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM responses WHERE score_real IS NOT NULL;")
    answered = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM responses;")
    total = cur.fetchone()[0]
    cur.close()
    conn.close()
    return answered, total

def analyze_traffic():
    """Analiza resultados del generador de tráfico"""
    if not os.path.exists(RESULTS_FILE):
        print(f"No encontré {RESULTS_FILE}")
        return None
    df = pd.read_csv(RESULTS_FILE)
    return df

def plot_stats(hits, misses, df):
    """Genera gráficos básicos"""
    # 1. Pie chart hits/misses
    plt.figure(figsize=(5,5))
    plt.pie([hits, misses], labels=["Hits", "Misses"], autopct="%1.1f%%", colors=["#4CAF50", "#F44336"])
    plt.title("Distribución de Hits vs Misses")
    plt.savefig("results/cache_hits_misses.png")
    plt.close()

    # 2. Histograma de latencias
    if df is not None and "latency_ms" in df.columns:
        plt.figure(figsize=(7,5))
        df["latency_ms"].hist(bins=20, color="#2196F3")
        plt.xlabel("Latencia (ms)")
        plt.ylabel("Frecuencia")
        plt.title("Distribución de latencias")
        plt.savefig("results/latency_distribution.png")
        plt.close()

    print("Gráficos guardados en results/")

if __name__ == "__main__":
    # Obtener métricas
    hits, misses = get_cache_stats()
    answered, total = get_db_stats()
    df = analyze_traffic()

    print(f"Cache hits: {hits}, misses: {misses}")
    print(f"Respuestas procesadas: {answered}/{total}")

    # Generar gráficos
    plot_stats(hits, misses, df)
