import sys, time
from pathlib import Path
import pandas as pd

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "src"))
sys.path.insert(0, str(R / "scripts"))
import passo5b_alpha as a  # noqa: E402
import passo6_latencia as lat  # noqa: E402
from freight.solver import Params, solve_policy  # noqa: E402


def test_janela_madura_exclui_truncamento_e_nao_resolvidos():
    d = lambda s: pd.Timestamp(s)
    obs = pd.DataFrame({"data_postagem": [d("2026-08-20"), d("2026-09-03"), d("2026-10-02"), d("2026-10-03")],
                        "data_pedido": [d("2026-08-19")] * 4})
    out = a.janela_madura(obs)
    assert list(out.data_postagem) == [d("2026-09-03"), d("2026-10-02")]


def test_solver_150_ceps_abaixo_de_10s():
    cells, info = lat.synth(150)
    t0 = time.perf_counter()
    r = solve_policy(cells, info, Params())
    assert r["status"] in ("optimal", "feasible")
    assert time.perf_counter() - t0 < 10
