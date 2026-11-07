#!/usr/bin/env bash
# Sanidade do ambiente: Python, pacotes, base oficial. Sai com 0 se tudo ok.
set -u
PY="${PYTHON:-/c/Users/Notebook/AppData/Local/Programs/Python/Python312/python.exe}"
BASE="base_csv_desafios/GoHacks Talent 2026 - Bases CSV dos desafios/transportes"
fail=0
[ -x "$PY" ] || { echo "FAIL: python nao encontrado em $PY"; exit 1; }
"$PY" --version
"$PY" -I -c "import ortools, pandas, pytest; print('ortools', ortools.__version__, '| pandas', pandas.__version__, '| pytest', pytest.__version__)" || fail=1
for f in envios.csv ocorrencias_entrega.csv cabecas_cep.csv politicas.csv dicionario_de_dados.md parametros.md; do
  [ -f "$BASE/$f" ] || { echo "FAIL: falta $BASE/$f"; fail=1; }
done
[ $fail -eq 0 ] && echo "init.sh: OK" || echo "init.sh: FALHOU"
exit $fail
