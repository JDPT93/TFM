"""Reversible score oracle in the logical X/CNOT/Toffoli gate set.

Qiskit is optional: the gate list can be checked on computational basis
states without allocating a vector with 2**num_qubits entries.
"""

from collections import Counter
from dataclasses import dataclass, field

from differential_attack import sbox_inverse_anf


@dataclass
class Circuit:
    num_qubits: int
    gates: list = field(default_factory=list)

    def x(self, target):
        self.gates.append((target,))

    def mcx(self, controls, target, ancillas):
        controls = list(controls)
        if len(controls) <= 2:
            self.gates.append(tuple(controls) + (target,))
            return
        needed = len(controls) - 2
        if len(ancillas) < needed:
            raise ValueError("Insufficient clean ancillas")
        chain = [(controls[0], controls[1], ancillas[0])]
        for i in range(1, needed):
            chain.append((ancillas[i - 1], controls[i + 1], ancillas[i]))
        self.gates.extend(chain)
        self.gates.append((ancillas[needed - 1], controls[-1], target))
        self.gates.extend(reversed(chain))

    def inverse(self):
        return Circuit(self.num_qubits, list(reversed(self.gates)))

    def apply_basis(self, state):
        for gate in self.gates:
            if all((state >> q) & 1 for q in gate[:-1]):
                state ^= 1 << gate[-1]
        return state

    def resources(self):
        counts = Counter(len(gate) for gate in self.gates)
        layers = [0] * self.num_qubits
        for gate in self.gates:
            layer = 1 + max(layers[q] for q in gate)
            for q in gate:
                layers[q] = layer
        return {"qubits": self.num_qubits, "toffoli": counts[3],
                "cnot": counts[2], "x": counts[1], "depth": max(layers)}

    def to_qiskit(self):
        from qiskit import QuantumCircuit
        qc = QuantumCircuit(self.num_qubits)
        for gate in self.gates:
            if len(gate) == 1:
                qc.x(*gate)
            elif len(gate) == 2:
                qc.cx(*gate)
            else:
                qc.ccx(*gate)
        return qc


def apply_inv_sbox(circuit, inputs, outputs, ancillas):
    for bit, coefficients in enumerate(sbox_inverse_anf()):
        for mask, coefficient in enumerate(coefficients):
            if coefficient:
                controls = [inputs[i] for i in range(4) if mask & (1 << i)]
                circuit.mcx(controls, outputs[bit], ancillas)


def increment(circuit, counter, flag, ancillas):
    # Descending order tests the OLD lower bits, then flips the LSB.
    for j in reversed(range(len(counter))):
        circuit.mcx([flag] + counter[:j], counter[j], ancillas)


def compare_ge(circuit, counter, result, theta, ancillas):
    """XOR [counter >= theta] into result and restore all workspace."""
    m = len(counter)
    if theta <= 0:
        circuit.x(result)
        return
    if theta >= 1 << m:
        return
    # [c >= theta] = 1 XOR [c < theta]. Disjoint prefix terms of c<theta.
    circuit.x(result)
    for j in range(m):
        if not (theta >> j) & 1:
            continue
        controls = counter[j:]
        zeros = [counter[j]] + [counter[i] for i in range(j + 1, m)
                                if not (theta >> i) & 1]
        for q in zeros:
            circuit.x(q)
        circuit.mcx(controls, result, ancillas)
        for q in reversed(zeros):
            circuit.x(q)


def build_score(pairs, m=None, b=4):
    """Return U_A and register indices. Pairs have form (P,P',C,C').

    Candidate encoding agrees with trial_b4 and trial_b8: the low nibble
    is k4 and (for b=8) the high nibble is k2.
    """
    if b not in (4, 8):
        raise ValueError("b must be 4 or 8")
    pairs = list(pairs)
    minimum_m = max(1, len(pairs).bit_length())
    if m is None:
        m = minimum_m
    if m < minimum_m:
        raise ValueError("Counter cannot represent every possible score")
    k = list(range(b))
    w = list(range(b, 3 * b))
    flag = 3 * b
    counter = list(range(flag + 1, flag + 1 + m))
    result = flag + 1 + m
    # Equality has b controls; the largest increment has m controls.
    ancillas = list(range(result + 1, result + 1 + max(b - 2, m - 2)))
    circuit = Circuit(ancillas[-1] + 1)
    offsets = (0,) if b == 4 else (0, 8)
    for _p, _pp, c, cp in pairs:
        predicate = Circuit(circuit.num_qubits)
        for half, ciphertext in enumerate((c, cp)):
            for fragment, offset in enumerate(offsets):
                inputs = k[4 * fragment:4 * fragment + 4]
                outputs = w[half * b + 4 * fragment:half * b + 4 * fragment + 4]
                constant = (ciphertext >> offset) & 15
                for i in range(4):
                    if constant & (1 << i):
                        predicate.x(inputs[i])
                apply_inv_sbox(predicate, inputs, outputs, ancillas)
                for i in range(4):
                    if constant & (1 << i):
                        predicate.x(inputs[i])
        for i in range(b):
            predicate.mcx([w[i]], w[b + i], ancillas)
        zeros = [w[b + i] for i in range(b) if not (0x66 >> i) & 1]
        for q in zeros:
            predicate.x(q)
        predicate.mcx(w[b:], flag, ancillas)
        for q in reversed(zeros):
            predicate.x(q)
        # Predicate retains w until its exact inverse is applied.
        circuit.gates.extend(predicate.gates)
        increment(circuit, counter, flag, ancillas)
        circuit.gates.extend(predicate.inverse().gates)
    registers = {"k": k, "w": w, "f": [flag], "c": counter,
                 "r": [result], "a": ancillas}
    return circuit, registers


def build_oracle(pairs, theta, m=None, b=4):
    """Return O_theta as a bit oracle. Prepare r in |-> externally.

    No initial Hadamards belong inside the oracle. The candidate state
    is arbitrary and all work registers start and end in |0>.
    """
    score, registers = build_score(pairs, m=m, b=b)
    oracle = Circuit(score.num_qubits, list(score.gates))
    compare_ge(oracle, registers["c"], registers["r"][0], theta, registers["a"])
    oracle.gates.extend(score.inverse().gates)
    return oracle, registers


def resource_bound(n_filtered, m, theta, b=4):
    """Counts for a worst-case constant load (all ciphertext bits set).

    X and depth are upper bounds. Toffoli/CNOT counts are exact for this
    synthesis and theta; they do not depend on the ciphertext constants.
    """
    pairs = [(0, 0, 0xFFFF, 0xFFFF)] * n_filtered
    oracle, _ = build_oracle(pairs, theta, m=m, b=b)
    return oracle.resources()
