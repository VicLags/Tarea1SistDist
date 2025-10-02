import os
import psycopg2
import pandas as pd

POSTGRES_DSN = os.getenv("POSTGRES_DSN", "postgresql://postgres:example@postgres:5432/appdb")
DATASET = os.getenv("DATASET", "/app/data/clean_10k.csv")

def init_db():
    conn = psycopg2.connect(POSTGRES_DSN)
    cur = conn.cursor()
    # Crear tabla si no existe
    cur.execute("""
        CREATE TABLE IF NOT EXISTS responses (
            id SERIAL PRIMARY KEY,
            pair_id TEXT,
            question TEXT NOT NULL,
            best_answer TEXT NOT NULL,
            llm_answer TEXT,
            score_real FLOAT,
            times_seen INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT now(),
            updated_at TIMESTAMP DEFAULT now()
        )
    """)
    conn.commit()
    cur.close()
    conn.close()

def load_data():
    df = pd.read_csv(DATASET)
    df = df.dropna(subset=["question", "best_answer"])
    print(f"Cargando {len(df)} filas desde {DATASET}")

    conn = psycopg2.connect(POSTGRES_DSN)
    cur = conn.cursor()

    for _, row in df.iterrows():
        cur.execute("""
            INSERT INTO responses (pair_id, question, best_answer)
            VALUES (%s, %s, %s)
            ON CONFLICT DO NOTHING
        """, (str(row["pair_id"]), row["question"], row["best_answer"]))

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Datos cargados en Postgres.")

if __name__ == "__main__":
    init_db()
    load_data()
