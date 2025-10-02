# loader/loader.py
import os
import psycopg2
from psycopg2 import sql
import time

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB = os.getenv("POSTGRES_DB", "appdb")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "example")
CSV_PATH = "/app/data/clean_10k.csv"

conn = None
for i in range(10):
    try:
        conn = psycopg2.connect(host=POSTGRES_HOST, port=POSTGRES_PORT, dbname=POSTGRES_DB, user=POSTGRES_USER, password=POSTGRES_PASSWORD)
        break
    except Exception as e:
        print("DB not ready, retrying...", e)
        time.sleep(2)
if conn is None:
    raise SystemExit("Could not connect to Postgres")

cur = conn.cursor()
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
);
""")
cur.execute("CREATE INDEX IF NOT EXISTS idx_pair_id ON responses(pair_id);")
conn.commit()

print("Starting COPY from", CSV_PATH)
with open(CSV_PATH, "r", encoding="utf-8") as f:
    
    cur.copy_expert(sql.SQL("COPY responses(pair_id, question, best_answer) FROM STDIN WITH CSV HEADER DELIMITER ','"), f)
conn.commit()
print("Imported rows:", cur.rowcount)
cur.close()
conn.close()
print("Load complete")
