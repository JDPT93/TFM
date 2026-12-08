"""Export tables directly from the recorded experiment, without rounding inputs."""
import json
import csv
from pathlib import Path
from statistics import mean
import ataque_diferencial as attack

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'resultados'
r = json.loads((DATA / 'qiskit.json').read_text())


def number(x, digits=0):
    if digits:
        return f'{x:.{digits}f}'.replace('.', ',')
    return f'{int(x):,}'.replace(',', r'\,')


def table(name, title, header, rows, spec, note):
    text = ('\\begin{table}[!htbp]\n\\caption['+title+']{'+title+'}\n'
            '\\label{tab:'+name+'}\n\\centering\n'
            '\\begin{tabularx}{\\linewidth}{@{}'+spec+'@{}}\n\\toprule\n'
            +' & '.join(r'{\bfseries '+h+'}' for h in header)+r' \\'+'\n\\midrule\n')
    text += '\n\\addlinespace[3pt]\n'.join(' & '.join(map(str,row))+r' \\' for row in rows)
    text += ('\n\\bottomrule\n\\end{tabularx}\n\\floatnote{'+note+
             ' Fuente: elaboración propia, a partir de \\texttt{resultados/qiskit.json}.}\n\\end{table}\n')
    (DATA/(name+'.tex')).write_text(text)


rows=[]
for x in r['full_oracle']:
    a=x['resources']
    rows.append([x['n_filtered'],a['qubits'],number(a['toffoli']),number(a['cnot']),number(a['x']),number(a['depth'])])
table('qiskit-circuito','Recursos exactos del oráculo simulado en Qiskit',
      [r'\(N\prime\)',r'\(q\)','Toffoli','CNOT',r'\(X\)','Profundidad'],rows,
      'c c R R R R',r'Los umbrales son 1, 2 y 4. Se cuentan las constantes reales de los pares; no son cotas de carga. La preparación y la difusión se contabilizan por separado.')
rows=[]
for x in r['full_oracle']:
    rows.append([x['n_filtered'],x['marked'],x['iterations'],number(x['marked_probability'],9),number(x['state_bytes']/2**20,0)])
table('qiskit-fase','Amplificación con el oráculo reversible completo',
      [r'\(N\prime\)',r'\(M\)',r'\(t\)',r'\(P_{\rm marcado}\)','Memoria (MiB)'],rows,
      'c C C R R',r'El error máximo de amplitud después de una llamada es \(5{,}56\cdot10^{-17}\). La probabilidad de auxiliares limpios difiere de uno en menos de \(8\cdot10^{-15}\). La memoria corresponde a un único vector de complejos de 128 bits.')
rows=[]
for x in r['full_oracle']:
    for c in x['compiled']:
        ops=c['operations']
        rows.append([x['n_filtered'],c['level'],number(ops['cx']),number(ops['t']+ops['tdg']),number(c['depth'])])
table('qiskit-transpilacion','Descomposición en puertas de uno y dos qubits',
      [r'\(N\prime\)','Nivel','CNOT',r'\(T+T^\dagger\)','Profundidad'],rows,
      'c C R R R',r'Base \(\{X,H,T,T^\dagger,\mathrm{CNOT}\}\), niveles de optimización 0 y 1, semilla de transpilación 37. No se fija conectividad de un dispositivo ni se incluyen corrección de errores o duraciones físicas.')
rows=[]
for n,t in r['thresholds'].items():
    test=r['testing'][n]
    rows.append([n,t['max_wrong'],t['min_correct'],t['theta'],max(x['max_incorrect'] for x in test),min(x['target_score'] for x in test)])
table('umbral-independiente','Calibración y evaluación del umbral fijo',
      [r'\(N\)',r'\shortstack{Máximo\\incorrecto\\calibración}',r'\shortstack{Mínimo\\correcto\\calibración}',r'\(\theta\)',r'\shortstack{Máximo\\incorrecto\\prueba}',r'\shortstack{Mínimo\\correcto\\prueba}'],rows,
      'c C C c C C',r'Calibración: semillas 1--30. Prueba: semillas 1001--1030. El umbral se fija antes de consultar las etiquetas de prueba.')
rows=[]
for n,tests in r['testing'].items():
    for mode,title in [('fixed','Fijo'),('diagnostic','Diagnóstico')]:
        d=[x[mode] for x in tests]
        cases=r'\('+r';\,'.join(str(sum(x['marked']==m for x in d)) for m in (0,1,2))+r'\)'
        rows.append([n,title,cases,sum(x['target_marked'] for x in d),number(mean(x['target_probability'] for x in d),6),number(sum(x['target_counts'] for x in d)/sum(x['shots'] for x in d),6)])
table('qiskit-validacion','Búsqueda de cuatro qubits en las muestras de prueba',
      [r'\(N\)','Umbral',r'Casos con \(M=0,1,2\)','Correcto\par marcado',r'\(\overline P_{k^*}\)','Frecuencia\par medida'],rows,
      'c L C C C C',r'Treinta claves por fila, tres iteraciones y 8192 medidas por clave. El umbral diagnóstico usa la clave conocida de cada prueba y solo sirve de control. El fijo utiliza exclusivamente la calibración previa.')
rows=[]
for x in r['exhaustive']:
    rows.append([x['seed'],number(x['characteristic_count']),number(x['differential_count']),number(x['filter_count']),number(x['beta'],7)])
table('enumeracion-exacta','Enumeración de los 65 536 textos claros por clave',
      ['Semilla','Característica','Diferencial','Superan filtro',r'\(\beta\) exacta'],rows,
      'c R R R R',r'Cada par aparece con sus dos orientaciones. Las probabilidades se obtienen dividiendo los recuentos por 65\,536; la tasa de la última columna se condiciona a que el par sea incorrecto.')
rows=[]
for x in r['scaling']:
    rows.append([x['n_filtered'],x['qubits'],number(x['toffoli']),number(x['depth']),number(16*(2**x['qubits'])/2**20)])
table('escalado-qiskit','Escalado del oráculo y memoria del vector de estado',
      [r'\(N\prime\)',r'\(q\)','Toffoli','Profundidad','Memoria (MiB)'],rows,
      'c C R R R',r'Pares de la semilla 7, \(\theta=\max(1,\lfloor N\prime/2\rfloor)\). Solo se generan los circuitos de las filas grandes; su vector completo no se simula. La memoria no incluye copias temporales ni el circuito.')
trace=r['trace']
rows=[[str(i+1)]+[r'\texttt{'+format(v,'04X')+'}' for v in pair] for i,pair in enumerate(trace['pairs'][:4])]
table('ejemplo-pares','Primeros pares filtrados de la semilla 7',
      ['Par',r'\(P\)',r'\(P\prime\)',r'\(C\)',r'\(C\prime\)'],rows,
      'c C C C C',r'Todos los valores son hexadecimales. La diferencia de entrada es \texttt{0B00}. Se muestran pares reales de la campaña, conservando el orden de generación.')
rows=[]
for k in range(16):
    rows.append([r'\texttt{'+format(k,'X')+'}']+[attack.score_fragment(trace['pairs'][:n],k,0) for n in (1,2,4)]+[trace['scores'][k]])
table('ejemplo-puntuaciones','Acumulación de puntuaciones en la variante reducida',
      [r'\(k\)',r'1 par',r'2 pares',r'4 pares','Todos los pares'],rows,
      'c C C C C',r'Los tres primeros tamaños son prefijos de la misma muestra. El candidato correcto es \texttt{3}; la última columna corresponde a los 5000 pares originales después del filtrado.')
print('Nueve tablas exportadas desde el registro JSON.')

(DATA/'tiempos-qiskit.tex').write_text(', '.join(number(x['seconds'],2) for x in r['full_oracle'][:-1])+' y '+number(r['full_oracle'][-1]['seconds'],2))
with (DATA/'busquedas-qiskit.csv').open('w',newline='') as f:
    fields=['n','seed','mode','theta','target','target_score','max_incorrect',
            'marked','target_marked','target_probability','shots','target_counts']
    writer=csv.DictWriter(f,fieldnames=fields)
    writer.writeheader()
    for n,rows in r['testing'].items():
        for row in rows:
            for mode in ['fixed','diagnostic']:
                theta=(r['thresholds'][n]['theta'] if mode=='fixed' else
                       (row['target_score']+row['max_incorrect']+1)//2)
                writer.writerow({**{k:row[k] for k in fields[:2]+fields[4:7]},
                                 'mode':mode,'theta':theta,
                                 **{k:row[mode][k] for k in fields[7:]}})
