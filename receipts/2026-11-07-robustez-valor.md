# Receipt: robustez (Passo 7) e valor de roteamento (Passo 8)

Commit inicial: b06d4fc · Data: 2026-11-07 · Arquivos: `scripts/passo7_robustez.py`, `scripts/passo8_valor.py`, `tests/test_robustez.py`, `progress.md`

## O que mudou
- `passo8_valor.py`: limite contrafactual por envio (prom_corr real), `EstimadorPontual` (P(T<=prom_corr) por carrier x p3 -> UF -> carrier), calibracao por carrier, politica "economia sem piorar", curva custo x meta, validacao observada (B5).
- Bug achado pelo teste: pandas 3 devolve chave em tupla em `groupby([col])`; o fallback por carrier nunca casava (3 estimadores). Corrigido.
- `tests/test_robustez.py`: 3 testes (p3_ok, calibracao sintetica, fallback).

## Evidencia
- `python -m pytest tests -q` -> 16 passed. `compileall -q src scripts tests` -> exit 0.
- `python -I scripts/passo8_valor.py` (~25 s), cortes 18/09 e 25/09:
  - Etapa 0: escolha real e a mais barata em **26,7%** dos envios; folga media a cotacao minima R$ 1,84 (9,1%).
  - Calibracao total: +0,9 / -0,5 pts (estimador absoluto antigo: -10 a -13). Por carrier: Rapido Sul +3,8/+4,7, Correio Agil -0,9/-6,6 (acima da meta de 2-3 pts).
  - Economia sem piorar (folga 0 / 0,02): R$ 0,84 / 1,05 (corte 18) e 0,73 / 1,07 (corte 25) sobre R$ 20,17-20,18 = 3,6-5,2%.
  - Pontualidade observada no teste do carrier escolhido (B5), real -> politica: 0,901 -> 0,926/0,928 e 0,894 -> 0,904/0,897.
  - Curva custo x meta (ph estimado): custo monotonico; meta 0,92 custa R$ 20,31 / 20,22 vs real 20,17 / 20,18.
- Tentativas do estimador: 3 (limite por envio; residuo por p3; pontualidade). So a 3a calibrou.

## Riscos residuos
- Capacidade/cota das transportadoras e efeito do prazo exibido (+0,4 d uteis em media) na conversao nao modelados.
- Apenas 2 cortes de 7 dias; B5 usa envios reais da transportadora escolhida, nao e experimento.
- Curva B4 nao reporta cobertura (% de envios factiveis) nem usa calibracao isotonica.
- Calibracao por carrier acima da meta (Correio Agil -6,6 pts no corte 25/09).
