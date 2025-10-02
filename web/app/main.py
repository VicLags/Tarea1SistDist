import os
import json
import hashlib
import asyncio
import asyncpg
import redis.asyncio as aioredis
from fastapi import FastAPI
from pydantic import BaseModel
from celery import Celery

POSTGRES_DSN = os.getenv("POSTGRES_DSN", "postgresql://postgres:example@postgres:5432/appdb")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
BROKER_URL = os.getenv("BROKER_URL", "pyamqp://guest@rabbitmq//")
RESULT_BACKEND = os.getenv("RESULT_BACKEND", "redis://redis:6379/1")

BLOCK_ON_MISS = os.getenv("BLOCK_ON_MISS", "true").lower() == "true"
RESULT_TIMEOUT_S = int(os.getenv("RESULT_TIMEOUT_S", "8"))


celery_app = Celery('webtasks', broker=BROKER_URL, backend=RESULT_BACKEND)


def mkkey(question: str) -> str:
    return hashlib.sha256(question.strip().lower().encode("utf-8")).hexdigest()

app = FastAPI()

class Query(BaseModel):
    question: str

@app.on_event("startup")
async def startup():
 
    app.state.db_pool = await asyncpg.create_pool(dsn=POSTGRES_DSN)

    app.state.redis = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

@app.on_event("shutdown")
async def shutdown():
    await app.state.db_pool.close()
    await app.state.redis.close()


@app.post("/query")
async def query(q: Query):
    key = mkkey(q.question)
    r = app.state.redis


    cached = await r.get(key)
    if cached:
        data = json.loads(cached)
        await r.incr("cache:hits")
      
        async with app.state.db_pool.acquire() as conn:
            await conn.execute(
                "UPDATE responses SET times_seen = times_seen + 1, updated_at = now() WHERE pair_id = $1",
                data.get("pair_id"),
            )
        return {
            "answer": data.get("llm_answer"),
            "cached": True,
            "score": data.get("score"),
        }

  
    async with app.state.db_pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT pair_id FROM responses WHERE question = $1 LIMIT 1", q.question
        )
        if not row:
            await r.incr("cache:misses")
            return {"error": "question not found in DB"}, 404

        pair_id = row["pair_id"]

 
    async_result = celery_app.send_task(
        "tasks.process_question", args=[pair_id, q.question], queue="llm_tasks"
    )
    await r.incr("cache:misses")

    if BLOCK_ON_MISS:
        try:
        
            res = async_result.get(timeout=RESULT_TIMEOUT_S)
            cached = await r.get(key)
            if cached:
                data = json.loads(cached)
                return {
                    "answer": data.get("llm_answer"),
                    "cached": False,
                    "score": data.get("score"),
                }
            else:
                return {"status": "processed_but_no_cache", "info": res}
        except Exception as e:
            return {"status": "enqueued", "task_id": async_result.id, "error": str(e)}
    else:
        return {"status": "enqueued", "task_id": async_result.id}

from fastapi.responses import JSONResponse
import time


latency_hits = []
latency_misses = []

@app.middleware("http")
async def add_latency_metrics(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000  # ms
    path = request.url.path
    if path == "/query":
       
        try:
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            data = json.loads(body)
            if data.get("cached"):
                latency_hits.append(elapsed)
            else:
                latency_misses.append(elapsed)
            response.body_iterator = iter([body])
        except Exception:
            pass
    return response

@app.get("/metrics")
async def metrics():
    r = app.state.redis
    hits = await r.get("cache:hits") or 0
    misses = await r.get("cache:misses") or 0

    avg_hit = sum(latency_hits) / len(latency_hits) if latency_hits else 0
    avg_miss = sum(latency_misses) / len(latency_misses) if latency_misses else 0

    return JSONResponse({
        "cache_hits": int(hits),
        "cache_misses": int(misses),
        "avg_latency_hit_ms": round(avg_hit, 2),
        "avg_latency_miss_ms": round(avg_miss, 2),
        "total_queries": int(hits) + int(misses)
    })
