"""Mede a latencia de solve_policy com CEPs sinteticos (default 594 x 5 transportadoras).
Uso: python -I scripts/passo6_latencia.py [n_ceps] [limite_s]
"""
import sys, time
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from freight.solver import Params, solve_policy

CARRIERS = ["ViaLog", "RapidoSul", "ExpressaJa", "CorreioAgil", "TransNorte"]


def synth(n_ceps: int, n_car: int = 5, seed: int = 0):
    rng = np.random.default_rng(seed)
    ceps = [f"{i:05d}" for i in range(n_ceps)]
    cells = pd.DataFrame(
        [(c, k, int(rng.integers(3, 12)), bool(rng.random() < 0.15), float(rng.uniform(12, 30)))
         for c in ceps for k in CARRIERS[:n_car]],
        columns=["cep5", "carrier", "d_final", "low_confidence", "cost"])
    info = pd.DataFrame({"cep5": ceps, "V": rng.integers(50, 500, n_ceps).astype(float),
                         "margin": rng.uniform(20, 60, n_ceps),
                         "d_comp": rng.integers(4, 8, n_ceps).astype(float),
                         "p_comp": rng.uniform(15, 22, n_ceps)})
    return cells, info


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 594
    cells, info = synth(n)
    carga = info.V.sum()
    # frouxo: restricoes nao ativas; apertado: l_max < demanda da melhor, b_max baixo (forca folgas e B&B)
    for nome, lmax, lmin, bmax in [("frouxo", 0.35, 0.05, 1.0), ("apertado", 0.22, 0.15, 0.01)]:
        p = Params(b_max=bmax * carga * 20,
                   l_max={k: lmax * carga for k in CARRIERS},
                   l_min={k: lmin * carga for k in CARRIERS})
        t0 = time.perf_counter()
        r = solve_policy(cells, info, p)
        dt = time.perf_counter() - t0
        print(f"{nome}: ceps={n} celulas={len(cells)} status={r['status']} tempo={dt:.2f}s "
              f"alertas={len(r.get('alerts', []))} subsidio={r.get('subsidy', float('nan')):.0f} "
              f"obj={r.get('objective', float('nan')):.1f}")


if __name__ == "__main__":
    main()
