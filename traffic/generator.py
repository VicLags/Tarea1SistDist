# traffic/generator.py
import argparse, asyncio, aiohttp, pandas as pd, random, time, numpy as np
from pathlib import Path

async def send_request(session, url, question):
    start = time.perf_counter()
    try:
        async with session.post(url, json={"question": question}, timeout=15) as resp:
            text = await resp.text()
            elapsed = (time.perf_counter() - start) * 1000
            return resp.status, elapsed, text
    except Exception as e:
        elapsed = (time.perf_counter() - start) * 1000
        return f"error:{str(e)}", elapsed, None

async def generator_poisson(session, url, questions, lam, total):
    results=[]
    for i in range(total):
        q = random.choice(questions)
        status, elapsed, _ = await send_request(session, url, q)
        results.append((status, elapsed))
        wait = np.random.exponential(1/lam)
        await asyncio.sleep(wait)
    return results

async def generator_bursty(session, url, questions, burst_size, pause, total):
    results=[]
    sent=0
    while sent<total:
        for _ in range(min(burst_size, total-sent)):
            q = random.choice(questions)
            status, elapsed, _ = await send_request(session, url, q)
            results.append((status, elapsed))
            sent+=1
        await asyncio.sleep(pause)
    return results

async def main(args):
    df = pd.read_csv(args.dataset)
    questions = df["question"].dropna().tolist()
    url = args.url
    async with aiohttp.ClientSession() as session:
        if args.dist == "poisson":
            res = await generator_poisson(session, url, questions, args.lam, args.n)
        else:
            res = await generator_bursty(session, url, questions, args.burst_size, args.pause, args.n)
    out = pd.DataFrame(res, columns=["status","latency_ms"])
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print("Saved results to", args.output)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="/app/data/clean_10k.csv")
    parser.add_argument("--url", default="http://web:8000/query")
    parser.add_argument("--dist", choices=["poisson","bursty"], default="poisson")
    parser.add_argument("--lam", type=float, default=1.0)
    parser.add_argument("--burst_size", type=int, default=20)
    parser.add_argument("--pause", type=float, default=5.0)
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--output", default="/app/results/traffic_results.csv")
    args = parser.parse_args()
    asyncio.run(main(args))
