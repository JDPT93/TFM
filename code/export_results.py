"""Export report tables and search records from recorded experiment data."""
import csv
import json
from pathlib import Path
from statistics import mean

import differential_attack as attack

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'results'
REPORT_TEXT = json.loads((ROOT / 'resources' / 'report.es.json').read_text())
r = json.loads((DATA / 'qiskit.json').read_text())


def number(value, digits=0):
    if digits:
        return f'{value:.{digits}f}'.replace('.', ',')
    return f'{int(value):,}'.replace(',', r'\,')


def write_table(name, rows):
    settings = REPORT_TEXT['tables'][name]
    title = settings['title']
    headers = settings['headers']
    columns = settings['columns']
    note = settings['note'] + ' ' + REPORT_TEXT['source_note']
    text = ('\\begin{table}[!htbp]\n\\caption[' + title + ']{' + title + '}\n'
            '\\label{tab:' + name + '}\n\\centering\n'
            '\\begin{tabularx}{\\linewidth}{@{}' + columns + '@{}}\n\\toprule\n'
            + ' & '.join(r'{\bfseries ' + item + '}' for item in headers)
            + r' \\' + '\n\\midrule\n')
    text += '\n\\addlinespace[3pt]\n'.join(
        ' & '.join(map(str, row)) + r' \\' for row in rows)
    text += ('\n\\bottomrule\n\\end{tabularx}\n\\floatnote{' + note
             + '}\n\\end{table}\n')
    (DATA / (name + '.tex')).write_text(text)


rows=[]
for x in r['full_oracle']:
    a=x['resources']
    rows.append([x['n_filtered'],a['qubits'],number(a['toffoli']),number(a['cnot']),number(a['x']),number(a['depth'])])
write_table('qiskit-circuit', rows)
rows=[]
for x in r['full_oracle']:
    rows.append([x['n_filtered'],x['marked'],x['iterations'],number(x['marked_probability'],9),number(x['state_bytes']/2**20,0)])
write_table('qiskit-phase', rows)
rows=[]
for x in r['full_oracle']:
    for c in x['compiled']:
        ops=c['operations']
        rows.append([x['n_filtered'],c['level'],number(ops['cx']),number(ops['t']+ops['tdg']),number(c['depth'])])
write_table('qiskit-transpilation', rows)
rows=[]
for n,t in r['thresholds'].items():
    test=r['testing'][n]
    rows.append([n,t['max_wrong'],t['min_correct'],t['theta'],max(x['max_incorrect'] for x in test),min(x['target_score'] for x in test)])
write_table('independent-threshold', rows)
rows=[]
for n,tests in r['testing'].items():
    for mode in ('fixed', 'diagnostic'):
        title = REPORT_TEXT['mode_labels'][mode]
        d=[x[mode] for x in tests]
        cases=r'\('+r';\,'.join(str(sum(x['marked']==m for x in d)) for m in (0,1,2))+r'\)'
        rows.append([n,title,cases,sum(x['target_marked'] for x in d),number(mean(x['target_probability'] for x in d),6),number(sum(x['target_counts'] for x in d)/sum(x['shots'] for x in d),6)])
write_table('qiskit-validation', rows)
rows=[]
for x in r['exhaustive']:
    rows.append([x['seed'],number(x['characteristic_count']),number(x['differential_count']),number(x['filter_count']),number(x['beta'],7)])
write_table('exact-enumeration', rows)
rows=[]
for x in r['scaling']:
    rows.append([x['n_filtered'],x['qubits'],number(x['toffoli']),number(x['depth']),number(16*(2**x['qubits'])/2**20)])
write_table('qiskit-scaling', rows)
trace=r['trace']
rows=[[str(i+1)]+[r'\texttt{'+format(v,'04X')+'}' for v in pair] for i,pair in enumerate(trace['pairs'][:4])]
write_table('sample-pairs', rows)
rows=[]
for k in range(16):
    rows.append([r'\texttt{'+format(k,'X')+'}']+[attack.score_fragment(trace['pairs'][:n],k,0) for n in (1,2,4)]+[trace['scores'][k]])
write_table('sample-scores', rows)
print('Exported nine tables from the experiment record.')

(DATA/'qiskit-timings.tex').write_text(', '.join(number(x['seconds'],2) for x in r['full_oracle'][:-1])+REPORT_TEXT['list_separator']+number(r['full_oracle'][-1]['seconds'],2))
with (DATA/'qiskit_searches.csv').open('w',newline='') as f:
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
