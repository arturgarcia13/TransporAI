"""Passo 10: backtest do copiloto do gerente (padrao vs sistema), hold-out temporal.
Cortes 18/09 e 25/09, LAG=10, teste = 7 dias seguintes; IC95 bootstrap por envio (2000).
Uso: python -I scripts/passo10_backtest_gestor.py"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from freight.impacto import backtest  # noqa: E402


def main():
    n_min = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    print(f"n_min = {n_min}")
    df = backtest(n_min=n_min)
    pd.set_option("display.width", 200)
    for escopo in ("trocados", "todos"):
        print(f"\n== escopo: {escopo} (padrao = transportadora padrao do site; sistema = proposta aplicada, 1 por prefixo)")
        d = df[df.escopo == escopo].copy()
        d["IC95(delta)"] = [f"[{a:+.3f}, {b:+.3f}]" for a, b in zip(d.ic_lo, d.ic_hi)]
        print(d[["corte", "metrica", "n_envios", "n_prefixos", "padrao", "sistema", "delta", "IC95(delta)",
                 "ic_exclui_0", "favoravel"]].round(3).to_string(index=False))
    print("\nLimites: n pequeno/ruidoso => ver n_envios e se o IC exclui 0; bootstrap por envio ignora "
          "correlacao dentro do prefixo; pontualidade = observada (B5) no teste, excl. o proprio envio; "
          "conversao nao identificavel e nao afirmada; frete cobrado inalterado.")


if __name__ == "__main__":
    main()
