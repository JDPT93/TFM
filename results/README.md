This directory contains results from local runs of the code included in the thesis.

- `qiskit.json`: package versions, source SHA-256 hashes, seeds, scores, thresholds, 120 search results, three full-oracle simulations and three exhaustive enumerations.
- `qiskit_searches.csv`: one row per search circuit, with 8192 shots per row.
- `qiskit_execution.txt`: Qiskit experiment output.
- `classical_reference.txt`: reference results for 4-bit and 8-bit subkeys.
- `test_results.txt`: output from the 14 automated tests.
- The `.tex` files contain tables and timings exported from the JSON record and included in the thesis.

Run these commands from the repository root:

```sh
python3 -m pip install -r code/requirements.txt
python3 -u code/qiskit_experiments.py > results/qiskit_execution.txt 2>&1
python3 code/export_results.py
python3 code/differential_attack.py > results/classical_reference.txt
python3 -m unittest discover -s code -p 'test_*.py' -v > results/test_results.txt 2>&1
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

Calibration uses seeds 1-30 and testing uses seeds 1001-1030. Sample sizes share prefixes within each key. Timings depend on the machine. The four-qubit search circuits encode classical scores in a diagonal matrix and do not represent the cost of the complete sequential oracle. The full oracle is simulated separately for 1, 2 and 4 pairs; larger instances are generated and counted.
