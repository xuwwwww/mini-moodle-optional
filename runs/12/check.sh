#!/usr/bin/env bash
set -euo pipefail
root=$(pwd)
out="$root/runs/12"
mkdir -p "$out"
tmp=$(mktemp -d /tmp/optional12.XXXXXXXX)
echo "$tmp"
python3 -m venv "$tmp/env"
source "$tmp/env/bin/activate"
pip install -q Flask==3.1.3 coverage==7.16.2 mutmut==3.3.1 pytest==8.3.5
pip check
pip freeze > "$out/packages.txt"
python -V >> "$out/packages.txt"
run_suite() (
    count=$1
    dest="$out/$count"
    mkdir -p "$tmp/$count/tests" "$dest"
    cp -r optional_app setup.cfg "$tmp/$count/"
    for f in tests/test_*.py; do
        if [[ "$count" == 24 && "$f" == tests/test_assignment_changes.py ]]; then continue; fi
        cp "$f" "$tmp/$count/tests/"
    done
    cd "$tmp/$count"
    sha256sum optional_app/*.py tests/*.py setup.cfg > "$dest/files.txt"
    coverage run --branch -m unittest discover -s tests -v > "$dest/tests.txt" 2>&1
    grep "Ran $count tests" "$dest/tests.txt"
    coverage json -o "$dest/coverage.json"
    coverage report -m optional_app/assignment_management.py | tee "$dest/coverage.txt"
    mutmut run --max-children 3 > run.log 2>&1 || { tail -c 600 run.log; exit 1; }
    cp mutants/optional_app/assignment_management.py.meta "$dest/mutations.json"
    mutmut results > "$dest/survivors.txt"
    wc -l "$dest/survivors.txt"
    cp mutants/optional_app/assignment_management.py "$tmp/$count/generated.py"
)
run_suite 24 &
p=$!
run_suite 28 &
q=$!
wait "$p"
wait "$q"
cmp "$tmp/24/generated.py" "$tmp/28/generated.py"
sha256sum "$tmp/28/generated.py" | cut -d' ' -f1 > "$out/mutants.sha256"
echo "Same generated mutants verified."
