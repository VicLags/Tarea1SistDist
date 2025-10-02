#!/usr/bin/env python3
"""
Versión robusta para extraer N pares (question, best_answer) desde train.csv.
Intenta:
  1) leer con header estándar y detectar columnas por nombre
  2) leer con header=None si no hay nombres
  3) elegir automáticamente las 2 columnas con mayor longitud media de texto
"""
import argparse
import pandas as pd
import os
import sys
import csv
import traceback

POSSIBLE_Q_NAMES = ["question", "question_text", "question_title", "question_body", "title"]
POSSIBLE_A_NAMES = ["best_answer", "best_answer_text", "answer", "answer_text", "best"]

def try_read(path, **kwargs):
    try:
        return pd.read_csv(path, **kwargs)
    except Exception as e:
        return None

def find_named_columns(df):
    cols = [c.lower() for c in df.columns.astype(str)]
    qcol = None
    acol = None
    for name in POSSIBLE_Q_NAMES:
        if name in cols:
            qcol = df.columns[cols.index(name)]
            break
    for name in POSSIBLE_A_NAMES:
        if name in cols:
            acol = df.columns[cols.index(name)]
            break
    return qcol, acol

def choose_two_longest_text_cols(df, min_nonnull_frac=0.01):
    
    lengths = {}
    for c in df.columns:
        if df[c].dtype == object or pd.api.types.is_string_dtype(df[c]):
            nonnull = df[c].dropna()
            if len(nonnull) < max(1, int(len(df) * min_nonnull_frac)):
                lengths[c] = 0
            else:
                lengths[c] = nonnull.astype(str).map(len).mean()
        else:
            lengths[c] = 0

    sorted_cols = sorted(lengths.items(), key=lambda x: x[1], reverse=True)
    if len(sorted_cols) < 2:
        return None, None
    return sorted_cols[0][0], sorted_cols[1][0]

def main(args):
    path = args.input
    if not os.path.exists(path):
        print(f"ERROR: no existe {path}", file=sys.stderr); sys.exit(1)

    print("Intentando leer CSV (modo estándar)...")
    df = try_read(path, low_memory=False)
    if df is None:
        print("Lectura estándar falló, intentando con engine='python' y sep=',' ...")
        df = try_read(path, engine='python', sep=',', low_memory=False)

    if df is None:
        print("Intentando con header=None (sin cabecera)...")
        df = try_read(path, header=None, low_memory=False)

    if df is None:
        print("No se pudo leer el CSV con intentos básicos. Abortando.")
        sys.exit(1)

    print(f"Columnas detectadas: {list(df.columns)[:10]}{'...' if len(df.columns)>10 else ''}")

    qcol, acol = find_named_columns(df)
    if qcol and acol:
        print(f"Encontradas columnas por nombre: question={qcol}, answer={acol}")
    else:
     
        print("No se encontraron las columnas por nombre. Aplicando heurística de longitud media por columna...")
        qcol, acol = choose_two_longest_text_cols(df)
        if qcol is None or acol is None:
            print("No pude identificar dos columnas válidas. Muestra de primeras filas:")
            print(df.head(5).to_string())
            sys.exit(1)
        print(f"Heurística seleccionó columnas: question='{qcol}', answer='{acol}'")
  
    df = df[[qcol, acol]].rename(columns={qcol: "question", acol: "best_answer"})
    print(f"Usando columnas: question, best_answer. Filas iniciales: {len(df):,}")

  
    df = df.dropna(subset=["question", "best_answer"])
    df["question"] = df["question"].astype(str).str.strip()
    df["best_answer"] = df["best_answer"].astype(str).str.strip()
    df = df[(df["question"] != "") & (df["best_answer"] != "")]
    print(f"Filas tras limpieza básica: {len(df):,}")

    if args.drop_duplicates:
        before = len(df)
        df = df.drop_duplicates(subset=["question", "best_answer"])
        print(f"Duplicados quitados: {before-len(df):,} (ahora {len(df):,})")

   
    if args.min_len and args.min_len > 0:
        mask = (df["question"].map(lambda s: len(str(s).split())) >= args.min_len) & (df["best_answer"].map(lambda s: len(str(s).split())) >= args.min_len)
        df = df[mask]
        print(f"Filas tras filtro min_len={args.min_len}: {len(df):,}")

    if len(df) == 0:
        print("ERROR: No quedan filas después de los filtros.", file=sys.stderr)
        sys.exit(1)


    n = args.n
    if len(df) < n:
        print(f"ATENCIÓN: hay menos filas ({len(df):,}) que la muestra solicitada ({n}). Se devolverán todas las disponibles (mezcladas).")
        sample_df = df.sample(frac=1.0, random_state=args.seed)
    else:
        sample_df = df.sample(n=n, random_state=args.seed)

    sample_df = sample_df.reset_index(drop=True)
    sample_df.insert(0, "pair_id", sample_df.index.astype(str))
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    sample_df.to_csv(args.output, index=False)
    print(f"Guardado CSV de salida en: {args.output}  (filas: {len(sample_df):,})")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--n", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min_len", type=int, default=3)
    parser.add_argument("--drop_duplicates", action="store_true")
    args = parser.parse_args()
    main(args)
