#!/usr/bin/env bash
# Reproduce everything: data -> train (+ablation) -> evaluate -> integration cases (about 4 minutes, CPU only)
set -e
export PYTHONPATH=src
python -m hlp07.data_gen
python -m hlp07.pipeline
python -m hlp07.evaluate
python -m unittest tests.test_integration -v || true   # 2 known failing cases, see docs/HLP-07_report.md
