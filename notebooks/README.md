# Cuadernos de experimentación

Cada notebook contiene las funciones, constantes, datos de referencia y explicaciones necesarios para ejecutarse por separado. Puede copiarse un único `.ipynb` a una carpeta vacía y ejecutarlo con las dependencias instaladas. No necesita otros notebooks ni archivos de datos del repositorio.

Los identificadores y nombres de archivo están en inglés. Las explicaciones, comentarios y documentación interna están en español. Las salidas ejecutadas incluyen ecuaciones LaTeX, tablas y gráficos.

| Cuaderno | Contenido |
| --- | --- |
| [Ataque diferencial](01_differential_attack.ipynb) | Cifrador, DDT, filtro, puntuación directa e invertida, fragmentos de 4 y 8 bits y campaña sobre 30 claves. |
| [Oráculo reversible](02_reversible_oracle.ipynb) | ANF, registros, puertas, incremento, comparación, descomputación, simulación completa y recursos. |
| [Experimentos con Qiskit](03_qiskit_experiments.ipynb) | Calibración, 120 búsquedas, mediciones, incertidumbre y enumeración exacta. |
| [Resultados y reproducción](04_results_and_reproducibility.ipynb) | Campaña completa, tablas LaTeX, CSV, huellas de la implementación y 14 pruebas incluidas en las celdas. |

## Entorno

Desde la raíz del repositorio:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r notebooks/requirements.txt
```

Abrir el cuaderno en un editor compatible con Jupyter, seleccionar ese entorno como kernel y ejecutar todas las celdas en orden. No se requieren pandas ni SymPy. La referencia experimental utiliza Python 3.9.6, NumPy 2.0.2 y Qiskit 2.2.3.

Para ejecutar y guardar los cuatro archivos sin interfaz:

```sh
python - <<'PY'
from pathlib import Path
import nbformat
from nbclient import NotebookClient

root = Path.cwd()
for path in sorted((root / 'notebooks').glob('*.ipynb')):
    notebook = nbformat.read(path, as_version=4)
    NotebookClient(notebook, timeout=600, kernel_name='python3',
                   resources={'metadata': {'path': str(path.parent)}}).execute()
    nbformat.validate(notebook)
    nbformat.write(notebook, path)
    print(path.name)
PY
```

## Salidas y verificación

Las salidas quedan incorporadas en los `.ipynb`. Los archivos adicionales se escriben en `generated/<nombre_del_cuaderno>/`, dentro del directorio de ejecución. Cada cuaderno genera sus propios datos a partir de las semillas y no lee las salidas de los demás.

El primero conserva la campaña clásica en `classical_reference.txt`. El tercero guarda la campaña de Qiskit. El cuarto genera `qiskit.json`, `qiskit_execution.txt`, nueve tablas LaTeX, `qiskit-timings.tex`, `qiskit_searches.csv` y `test_results.txt`.

La referencia incluida en los cuadernos tercero y cuarto verifica todos los resultados científicos, excluyendo tiempos de ejecución, metadatos del entorno y procedencia del código. Las nueve tablas y el CSV se comparan con huellas de referencia incluidas en el cuarto cuaderno. Los tiempos se miden de nuevo en cada ejecución.

Las huellas del manifiesto identifican las constantes y funciones ejecutadas, agrupadas en cifrado, oráculo y protocolo. Se calculan a partir de las definiciones en memoria. Las pruebas y los valores de referencia aportan la validación numérica adicional.

Las búsquedas amplias usan un oráculo diagonal de cuatro qubits con puntuaciones calculadas clásicamente. El oráculo reversible completo se simula para uno, dos y cuatro pares. Las instancias mayores se construyen y se cuentan. La evaluación es ideal, sin ruido ni ejecución en hardware cuántico.
