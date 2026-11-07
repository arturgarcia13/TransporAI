"""Passo 5b: backtest de alpha (0,80-0,90) com correcao do vies de censura.

Viés no Passo 5: o teste so tinha entregues ou vencidos, e o inicio dos portais (03/09)
trunca ago. Janela livre de vies = data_postagem em [03/09, REF-31d]: portal completo e
desfecho resolvido (entregue, falha ou > 31 dias). Split temporal 80/20 dentro da janela;
treino e teste usam so a janela. Tambem imprime o regime antigo (bruto) para comparacao.
Uso: python -I scripts/passo5b_alpha.py
"""
import sys, itertools
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import passo5_backtest as b
from freight.dstar import CENSURA

INI = pd.Timestamp("2026-09-03")
FIM = b.REF - pd.Timedelta(days=CENSURA)


def janela_madura(obs: pd.DataFrame) -> pd.DataFrame:
    return obs[(obs.data_postagem >= INI) & (obs.data_postagem <= FIM)]


def split(obs: pd.DataFrame):
    corte = obs.data_pedido.quantile(0.8)
    return obs[obs.data_pedido <= corte], obs[obs.data_pedido > corte], corte


def main():
    obs = b.build_obs()
    mad = janela_madura(obs)
    train, test, corte = split(mad)
    print(f"janela postagem {INI:%Y-%m-%d}..{FIM:%Y-%m-%d}: {len(mad)} obs | corte {corte:%Y-%m-%d} "
          f"| treino {len(train)} | teste {len(test)} | censurado no teste {(test['T'] == CENSURA).mean():.3f}")
    print(f"baseline prazo atual: cumprimento {(test['T'] <= test.prom_corr).mean():.3f} "
          f"prazo medio {test.prom_corr.mean():.2f}")
    rows = []
    for a, m, z in itertools.product([0.80, 0.82, 0.85, 0.90], [10, 30, 60], [0.0, 0.5, 1.0]):
        r = b.evaluate(train, test, m=m, z=z, alpha=a)
        rows.append(dict(alpha=a, **r))
    r = pd.DataFrame(rows).drop(columns="n_test")
    print(r.round(3).to_string(index=False))
    ok = r[r.cumprimento >= 0.92]
    if len(ok):
        print("menor prazo com cumprimento >= 92%:", ok.sort_values("prazo_medio").iloc[0].round(3).to_dict())
    else:
        print("nenhuma combinacao atinge 92%")


if __name__ == "__main__":
    main()
