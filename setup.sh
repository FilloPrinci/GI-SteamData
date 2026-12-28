#!/usr/bin/env bash
# Prepara tutto in locale, dentro la cartella del progetto. Si può rilanciare.
set -euo pipefail
cd "$(dirname "$0")"

missing=()
command -v javac >/dev/null || missing+=(java-devel)
command -v g++ >/dev/null || missing+=(gcc-c++)
command -v initdb >/dev/null || compgen -G "/usr/lib/postgresql/*/bin/initdb" >/dev/null \
    || missing+=(postgresql-server)
python3 -c 'import sysconfig, os, sys
sys.exit(not os.path.exists(sysconfig.get_path("include") + "/Python.h"))' || missing+=(python3-devel)
if [ ${#missing[@]} -gt 0 ]; then
    echo "Mancano dei pacchetti di sistema. Installali e rilancia ./setup.sh:"
    echo "  sudo dnf install ${missing[*]}"
    exit 1
fi

[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -q --upgrade pip setuptools wheel
python -m pip install -q -r requirements.txt
python -c "import lucene" 2>/dev/null || python scripts/build_pylucene.py
scripts/db.sh start
python scripts/check_environment.py
