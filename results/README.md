# Registros experimentales

Los registros corresponden a la ejecución de referencia con Python 3.9.6, NumPy 2.0.2 y Qiskit 2.2.3. Los cuadernos están configurados para Python 3.11.15, pero sus salidas guardadas todavía proceden de la ejecución anterior. Al repetir la campaña, el manifiesto y los tiempos se generan con el entorno utilizado.

Esta carpeta conserva los resultados utilizados en la memoria:

- `qiskit.json`: versiones, semillas, huellas de las constantes y funciones ejecutadas, puntuaciones, umbrales, 120 búsquedas, tres simulaciones del oráculo completo y tres enumeraciones exactas.
- `qiskit_searches.csv`: una fila por circuito, con 8192 mediciones por fila.
- `qiskit_execution.txt`: registro de la campaña de Qiskit.
- `classical_reference.txt`: puntuaciones y resúmenes de la campaña clásica de 4 y 8 bits.
- `test_results.txt`: resultado de las 14 pruebas del cuarto cuaderno.
- Los archivos `.tex` contienen las tablas y los tiempos incluidos en la memoria.

La reproducción se realiza con los [cuadernos autónomos](../notebooks/README.md). Cada uno contiene sus propias definiciones y genera los datos que utiliza. El primero produce el registro clásico; el cuarto produce el manifiesto, las tablas, el CSV y las pruebas. Las salidas se guardan bajo `generated/<nombre_del_cuaderno>/` en el directorio de ejecución.

Desde la raíz del repositorio, después de ejecutar los cuadernos con el procedimiento indicado en su README, se pueden conservar los registros recién calculados con:

```sh
python - <<'PY'
from pathlib import Path
import shutil

root = Path.cwd()
generated = root / 'notebooks' / 'generated'
classical = generated / '01_differential_attack' / 'classical_reference.txt'
shutil.copy2(classical, root / 'results' / classical.name)
for source in (generated / '04_results_and_reproducibility').iterdir():
    if source.suffix in ('.json', '.tex', '.csv', '.txt'):
        shutil.copy2(source, root / 'results' / source.name)
PY
```

La calibración utiliza las semillas 1–30 y la prueba las semillas 1001–1030. Los tamaños comparten prefijos dentro de cada clave. Los tiempos dependen del equipo. Los circuitos diagonales de búsqueda aíslan la amplificación de amplitud; su coste no sustituye al del oráculo reversible secuencial.
