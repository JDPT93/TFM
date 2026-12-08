"""Reproducible Qiskit validation, held-out thresholds and exact enumeration.

The four-qubit diagonal oracle isolates search. Its construction uses classical
scores and is never counted as the cost of the sequential reversible oracle.
"""
import argparse
import hashlib
import json
import math
import platform
import random
import time
from pathlib import Path

import numpy as np
import qiskit
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import DiagonalGate
from qiskit.quantum_info import Statevector

import differential_attack as attack
from reversible_oracle import build_oracle


def cipher_arrays(keys):
    """Encrypt the entire block space; keep all three intermediate states."""
    state = np.arange(65536, dtype=np.uint32)
    rounds = []
    box = np.array(attack.SBOX, dtype=np.uint32)
    for r in range(4):
        state ^= keys[r]
        state = sum(box[(state >> shift) & 15] << shift
                    for shift in (0, 4, 8, 12))
        if r < 3:
            state = sum(((state >> i) & 1) << ((i % 4) * 4 + i // 4)
                        for i in range(16))
            rounds.append(state.copy())
    return state ^ keys[4], rounds


def dataset(seed, n=5000):
    rng = random.Random(seed)
    keys = attack.random_keys(rng)
    encrypted, rounds = cipher_arrays(keys)
    plaintexts = [rng.getrandbits(16) for _ in range(n)]
    pairs = [(p, p ^ attack.DELTA_P, int(encrypted[p]),
              int(encrypted[p ^ attack.DELTA_P])) for p in plaintexts]
    return keys, pairs, rounds


def trial(seed, n, keys, pairs, rounds):
    pairs = pairs[:n]
    filtered = attack.filtered_pairs(pairs)
    scores = attack.score_all_inverted(filtered, 4)
    target = keys[4] & 15
    return dict(seed=seed, n=n, n_filtered=len(filtered), target=target,
                scores=scores, target_score=scores[target],
                max_incorrect=max(s for k, s in enumerate(scores) if k != target),
                correct_pairs=sum(int(rounds[2][p] ^ rounds[2][pp]) == 0x0606
                                  for p, pp, _, _ in pairs))


def calibrated_threshold(training):
    """Frozen midpoint of training extremes; no held-out key is an input."""
    wrong = max(row['max_incorrect'] for row in training)
    correct = min(row['target_score'] for row in training)
    return (wrong + correct + 1) // 2, wrong, correct


def diffusion(qc, qubits):
    qc.h(qubits)
    qc.x(qubits)
    qc.h(qubits[-1])
    qc.mcx(qubits[:-1], qubits[-1])
    qc.h(qubits[-1])
    qc.x(qubits)
    qc.h(qubits)


def isolated_search(scores, theta, target, iterations=3, shots=8192, seed=1):
    marked = np.array(scores) >= theta
    qc = QuantumCircuit(4)
    qc.h(range(4))
    oracle = DiagonalGate(np.where(marked, -1.0, 1.0).astype(complex))
    for _ in range(iterations):
        qc.append(oracle, range(4))
        diffusion(qc, list(range(4)))
    state = Statevector.from_instruction(qc)
    state.seed(seed)
    counts = state.sample_counts(shots)
    m = int(marked.sum())
    angle = math.asin(math.sqrt(m / 16))
    marked_probability = math.sin((2 * iterations + 1) * angle) ** 2
    expected = marked_probability / m if marked[target] else (
        (1 - marked_probability) / (16 - m) if m < 16 else 0)
    actual = float(state.probabilities()[target])
    assert abs(actual - expected) < 1e-12
    return dict(marked=m, target_marked=bool(marked[target]),
                target_probability=actual, formula_probability=expected,
                shots=shots, target_counts=int(counts.get(format(target, '04b'), 0)),
                counts={str(k):int(v) for k,v in counts.items()})


def full_oracle_case(pairs, theta):
    started = time.perf_counter()
    oracle, registers = build_oracle(pairs, theta, b=4)
    oqc = oracle.to_qiskit()
    resources = oracle.resources()
    assert oqc.depth() == resources['depth']
    assert oqc.count_ops()['ccx'] == resources['toffoli']
    scores = attack.score_all_inverted(pairs, 4)
    marked = [k for k, s in enumerate(scores) if s >= theta]
    qc = QuantumCircuit(oracle.num_qubits)
    qc.h(registers['k'])
    result = registers['r'][0]
    qc.x(result)
    qc.h(result)
    qc.compose(oqc, inplace=True)
    state = Statevector.from_instruction(qc).data
    expected = np.zeros(len(state), dtype=complex)
    for k in range(16):
        sign = -1 if k in marked else 1
        expected[k] = sign / math.sqrt(32)
        expected[k | (1 << result)] = -sign / math.sqrt(32)
    phase_error = float(np.max(np.abs(state - expected)))
    assert phase_error < 1e-12
    angle = math.asin(math.sqrt(len(marked) / 16)) if marked else 0
    iterations = int(math.floor(math.pi / (4 * angle))) if angle else 0
    if iterations:
        diffusion(qc, registers['k'])
        for _ in range(1, iterations):
            qc.compose(oqc, inplace=True)
            diffusion(qc, registers['k'])
    # When no iterations are required, only the oracle action is checked.
    if iterations:
        final = Statevector.from_instruction(qc)
        probability = float(sum(final.probabilities(registers['k'])[k] for k in marked))
        expected_probability = math.sin((2 * iterations + 1) * angle) ** 2
        clean_probability = float(sum(abs(final.data[k])**2 +
                                      abs(final.data[k | (1 << result)])**2
                                      for k in range(16)))
        assert abs(probability - expected_probability) < 1e-11
        assert abs(clean_probability - 1) < 1e-11
    else:
        probability = expected_probability = len(marked) / 16
        clean_probability = 1.0
    compiled = []
    for level in (0, 1):
        native = transpile(oqc, basis_gates=['x','h','t','tdg','cx'],
                           optimization_level=level, seed_transpiler=37)
        compiled.append(dict(level=level, depth=native.depth(),
                             operations={str(k):int(v) for k,v in native.count_ops().items()}))
    return dict(n_filtered=len(pairs), theta=theta, scores=scores,
                resources=resources, phase_error=phase_error,
                iterations=iterations, marked=len(marked),
                marked_probability=probability, formula_probability=expected_probability,
                clean_probability=clean_probability, compiled=compiled,
                state_bytes=16*(1 << oracle.num_qubits),
                seconds=time.perf_counter()-started)


def exhaustive(seed):
    rng = random.Random(seed)
    keys = attack.random_keys(rng)
    encrypted, rounds = cipher_arrays(keys)
    p = np.arange(65536, dtype=np.uint32)
    pp = p ^ 0x0B00
    characteristic = np.ones(65536, dtype=bool)
    for state, difference in zip(rounds, (0x0040, 0x0220, 0x0606)):
        characteristic &= (state ^ state[pp]) == difference
    correct = (rounds[2] ^ rounds[2][pp]) == 0x0606
    delta = encrypted ^ encrypted[pp]
    allowed = np.array(sorted(attack.ALLOWED))
    survives = ((delta & 0xF0F0) == 0) & np.isin(delta & 15, allowed) & np.isin((delta >> 8) & 15, allowed)
    filtered = [(int(x),int(pp[x]),int(encrypted[x]),int(encrypted[pp[x]]))
                for x in p[survives]]
    scores4 = attack.score_all_inverted(filtered,4)
    scores8 = attack.score_all_inverted(filtered,8)
    return dict(seed=seed, keys=keys, characteristic_count=int(characteristic.sum()),
                differential_count=int(correct.sum()), filter_count=int(survives.sum()),
                beta=float((survives & ~correct).sum()/(~correct).sum()),
                scores4=scores4, scores8=scores8)


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    result=dict(environment=dict(python=platform.python_version(),qiskit=qiskit.__version__,
                                numpy=np.__version__, platform=platform.platform()),
                training_seeds=list(range(1,31)),test_seeds=list(range(1001,1031)),
                shots=8192, training={}, testing={}, full_oracle=[], exhaustive=[])
    def save():
        result['source_sha256']={str(p.relative_to(Path(__file__).resolve().parents[1])):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),Path(__file__).with_name('reversible_oracle.py'),
                      Path(__file__).with_name('differential_attack.py')]}
        (output/'qiskit.json').write_text(json.dumps(result,indent=2))
    for group,seeds in [('training',range(1,31)),('testing',range(1001,1031))]:
        for n in (1000,5000):result[group][str(n)]=[]
        for seed in seeds:
            keys,pairs,rounds=dataset(seed)
            for n in (1000,5000):
                result[group][str(n)].append(trial(seed,n,keys,pairs,rounds))
        print(group,'classical scores complete',flush=True)
    result['thresholds']={}
    for n in (1000,5000):
        theta,wrong,correct=calibrated_threshold(result['training'][str(n)])
        result['thresholds'][str(n)]=dict(theta=theta,max_wrong=wrong,min_correct=correct)
        for row in result['testing'][str(n)]:
            diagnostic=(row['max_incorrect']+row['target_score']+1)//2
            row['fixed']=isolated_search(row['scores'],theta,row['target'],seed=row['seed']+n)
            row['diagnostic']=isolated_search(row['scores'],diagnostic,row['target'],seed=row['seed']+n+40000)
    save()
    print('120 four-qubit Qiskit searches and measurements complete',flush=True)
    keys,pairs,_=dataset(7)
    filtered=attack.filtered_pairs(pairs)
    result['trace']=dict(seed=7,keys=keys,pairs=filtered[:8],scores=attack.score_all_inverted(filtered,4))
    for n in (1,2,4):
        subset=filtered[:n]
        theta=max(1,max(attack.score_all_inverted(subset,4)))
        print('full gate oracle, pairs=',n,flush=True)
        result['full_oracle'].append(full_oracle_case(subset,theta))
        save()
        print(result['full_oracle'][-1],flush=True)
    result['scaling']=[]
    _, scaling_pairs, _ = dataset(7, n=20000)
    scaling_pairs = attack.filtered_pairs(scaling_pairs)
    for n in (1,2,4,8,16,32,64,161):
        assert len(scaling_pairs) >= n
        oracle,_=build_oracle(scaling_pairs[:n],max(1,n//2),b=4)
        result['scaling'].append(dict(n_filtered=n,theta=max(1,n//2),**oracle.resources()))
    for seed in (1,7,19):
        result['exhaustive'].append(exhaustive(seed))
    save()
    print('Exact enumeration and resource scaling complete:',output/'qiskit.json',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path('results'))
    run(parser.parse_args().output)
