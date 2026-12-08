# Cuadernos de experimentación

Los cuatro cuadernos se pueden ejecutar por separado. Cada uno incluye sus funciones, constantes, datos de referencia y explicaciones. Para usar un cuaderno fuera del repositorio, basta con copiar el `.ipynb` e instalar las dependencias; no hace falta copiar otros cuadernos ni archivos de datos.

Los identificadores y nombres de archivo están en inglés, y las explicaciones y comentarios, en español. Las salidas guardadas en los cuadernos incluyen ecuaciones en LaTeX, tablas y gráficos.

| Cuaderno | Contenido |
| --- | --- |
| [Ataque diferencial](01_differential_attack.ipynb) | Implementación del cifrador y de la DDT, filtrado y puntuación directa e invertida. Incluye el análisis de fragmentos de 4 y 8 bits y una campaña sobre 30 claves. |
| [Oráculo reversible](02_reversible_oracle.ipynb) | Construcción a partir de la ANF: registros, puertas, incremento, comparación y descomputación. Incluye la simulación completa y el recuento de recursos. |
| [Experimentos con Qiskit](03_qiskit_experiments.ipynb) | Calibración y ejecución de 120 búsquedas, con mediciones, incertidumbre y enumeración exacta. |
| [Resultados y reproducción](04_results_and_reproducibility.ipynb) | Ejecución de la campaña completa y generación de tablas LaTeX y CSV. Incluye las huellas de la implementación y 14 pruebas en las propias celdas. |

## Entorno

Crea el entorno e instala las dependencias desde la raíz del repositorio:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r notebooks/requirements.txt
python -m ipykernel install --sys-prefix --name tfm-py311 \
    --display-name "Python 3.11 (TFM)"
```

Después, abre el cuaderno en un editor compatible con Jupyter, selecciona el kernel `Python 3.11 (TFM)` y ejecuta las celdas en orden. Los metadatos de los cuatro cuadernos indican Python 3.11.15. Las dependencias están fijadas en `requirements.txt`; no hacen falta pandas ni SymPy.

Las salidas guardadas y los registros de `results/` proceden de la ejecución de referencia con Python 3.9.6, NumPy 2.0.2 y Qiskit 2.2.3. Cambiar el intérprete no actualiza esas salidas: al ejecutar los cuadernos se generan de nuevo y el manifiesto registra las versiones utilizadas.

También puedes ejecutar los cuatro cuadernos y guardar sus salidas sin abrir Jupyter, con el entorno anterior activo:

```sh
python - <<'PY'
from pathlib import Path
import nbformat
from nbclient import NotebookClient

root = Path.cwd()
for path in sorted((root / 'notebooks').glob('*.ipynb')):
    notebook = nbformat.read(path, as_version=4)
    NotebookClient(notebook, timeout=600, kernel_name='tfm-py311',
                   resources={'metadata': {'path': str(path.parent)}}).execute()
    nbformat.validate(notebook)
    nbformat.write(notebook, path)
    print(path.name)
PY
```

## Salidas y verificación

Las salidas se guardan en los propios `.ipynb`. Los archivos adicionales quedan en `generated/<nombre_del_cuaderno>/`, dentro del directorio desde el que se ejecuta el cuaderno. Cada uno genera sus datos a partir de las semillas y no lee las salidas de los demás.

El primer cuaderno guarda la campaña clásica en `classical_reference.txt`, y el tercero guarda la campaña de Qiskit. El cuarto genera `qiskit.json`, `qiskit_execution.txt`, nueve tablas LaTeX, `qiskit-timings.tex`, `qiskit_searches.csv` y `test_results.txt`.

Los cuadernos tercero y cuarto comprueban todos los resultados científicos con la referencia incluida. De esa comparación se excluyen los tiempos de ejecución, los metadatos del entorno y la procedencia del código. En el cuarto cuaderno también se comparan las nueve tablas y el CSV con sus huellas de referencia. Los tiempos se vuelven a medir en cada ejecución.

El manifiesto recoge las huellas de las constantes y funciones ejecutadas, agrupadas en cifrado, oráculo y protocolo. Estas huellas se calculan a partir de las definiciones en memoria y permiten identificar qué implementación se ha usado. La comprobación numérica se hace con las pruebas y los valores de referencia.

Las búsquedas amplias usan un oráculo diagonal de cuatro qubits cuyas puntuaciones se calculan clásicamente. El oráculo reversible completo se simula para uno, dos y cuatro pares; para las instancias mayores se construye el circuito y se cuentan sus recursos. Todas las simulaciones son ideales, sin ruido. No se ejecutan circuitos en hardware cuántico.
