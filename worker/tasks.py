# worker/tasks.py
import os, time, json, hashlib
from celery import Celery
import psycopg2
import redis
from sentence_transformers import SentenceTransformer, util
import google.generativeai as genai


RABBIT_BROKER = os.getenv("BROKER_URL", "pyamqp://guest@rabbitmq//")
RESULT_BACKEND = os.getenv("RESULT_BACKEND", "redis://redis:6379/1")
POSTGRES_DSN = os.getenv("POSTGRES_DSN", "postgresql://postgres:example@postgres:5432/appdb")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
USE_FAKE = os.getenv("USE_FAKE_LLM", "true").lower() == "true"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", None)
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "3600"))

celery = Celery('tasks', broker=RABBIT_BROKER, backend=RESULT_BACKEND)

# init embeddings model lazily (costoso)
_model = None
def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer('all-MiniLM-L6-v2')
    return _model

# config Gemini
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# helpers
def mkkey(question: str) -> str:
    return hashlib.sha256(question.strip().lower().encode('utf-8')).hexdigest()

def call_gemini(question: str) -> str:
    if USE_FAKE:
        return None

    model = genai.GenerativeModel("gemini-1.0-pro")
   
    resp = model.generate_content(question)
    return resp.text.strip()

def compute_score(orig: str, lm: str) -> float:
    if lm is None:
        return 0.0
    model = get_model()
    a = model.encode(orig, convert_to_tensor=True)
    b = model.encode(lm, convert_to_tensor=True)
    sc = util.cos_sim(a, b).item()
  
    return float((sc + 1)/2) if sc < 0 else float(sc)  # opcional normalización, o dejar sc

@celery.task(bind=True, max_retries=3)
def process_question(self, pair_id: str, question: str):
    """Task: fetch best_answer from DB, call LLM (or fake), compute score, save to DB, write cache"""
    try:
        # Conectar Postgres
        conn = psycopg2.connect(POSTGRES_DSN)
        cur = conn.cursor()
        cur.execute("SELECT best_answer FROM responses WHERE pair_id = %s LIMIT 1", (pair_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError("pair_id not in DB")
        best_answer = row[0]

        # LLM
        if USE_FAKE:
            llm_answer = best_answer  # simulación
        else:
            llm_answer = call_gemini(question)
            if llm_answer is None:
                llm_answer = best_answer  # fallback

        # Scoring
        score = compute_score(best_answer, llm_answer)

        # DB update
        cur.execute("""
            UPDATE responses
            SET llm_answer = %s, score_real = %s, times_seen = times_seen + 1, updated_at = now()
            WHERE pair_id = %s
        """, (llm_answer, score, pair_id))
        conn.commit()
        cur.close()
        conn.close()

        # Cache write (Redis)
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
        key = mkkey(question)
        payload = json.dumps({"pair_id": pair_id, "llm_answer": llm_answer, "score": score, "ts": time.time()})
        r.set(key, payload, ex=CACHE_TTL)
        
        r.incr("cache:writes")

        return {"pair_id": pair_id, "score": score}
    except Exception as exc:
        try:
            self.retry(exc=exc, countdown=5)
        except Exception:
         
            r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
            r.lpush("dlq:failed_questions", json.dumps({"pair_id": pair_id, "question": question, "error": str(exc)}))
            raise
