Los archivos de este directorio proceden de ejecuciones locales del código incluido en la memoria.

- `qiskit.json`: versiones, huellas SHA-256 de los programas, semillas, puntuaciones, umbrales, resultados de 120 búsquedas, tres simulaciones del oráculo completo y tres enumeraciones exhaustivas.
- `busquedas-qiskit.csv`: una fila por circuito de búsqueda, con 8192 medidas por fila.
- `ejecucion-qiskit.txt`: salida de la campaña Qiskit.
- `referencia-clasica.txt`: salida de la campaña original para subclaves de 4 y 8 bits.
- `verificaciones.txt`: registro de las 14 pruebas automáticas.
- Los archivos `.tex` son tablas y tiempos exportados desde el JSON e incluidos en la memoria.

Desde la raíz del repositorio, con Python 3.9 o superior:

```sh
python3 -m pip install -r code/requirements-experimentos.txt
python3 -u code/experimentos_qiskit.py > resultados/ejecucion-qiskit.txt 2>&1
python3 code/exportar_resultados.py
python3 code/ataque_diferencial.py > resultados/referencia-clasica.txt
python3 -m unittest discover -s code -p 'test_*.py' -v > resultados/verificaciones.txt 2>&1
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

La calibración usa semillas 1–30 y la prueba 1001–1030. Dentro de cada clave se comparten prefijos entre tamaños de muestra. Los tiempos dependen del equipo. Los circuitos de búsqueda de cuatro qubits usan puntuaciones clásicas en una matriz diagonal y no representan el coste del oráculo secuencial completo; este último se simula por separado para 1, 2 y 4 pares y se cuenta para instancias mayores.
