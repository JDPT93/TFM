"""Regression checks for the differential attack and reversible arithmetic."""

import math
import random
import unittest

import differential_attack as attack
from reversible_oracle import (Circuit, apply_inv_sbox, build_oracle, build_score,
                     compare_ge, increment)


class AttackTests(unittest.TestCase):
    def test_inverse_sbox_and_permutation(self):
        for value in range(16):
            self.assertEqual(attack.INV_SBOX[attack.SBOX[value]], value)
        for bit in range(16):
            self.assertEqual(attack.permute(attack.permute(1 << bit)), 1 << bit)

    def test_ddt_in_appendix(self):
        from pathlib import Path
        rows = []
        source = Path(__file__).resolve().parents[1] / "appendices/appendix-a.tex"
        for line in source.read_text().splitlines():
            cells = line.split(" & ")
            if len(cells) == 17 and len(cells[0]) == 1:
                rows.append([int(cell.strip().rstrip("\\").strip()) for cell in cells[1:]])
        expected = [[sum(attack.SBOX[x] ^ attack.SBOX[x ^ dx] == dy for x in range(16))
                     for dy in range(16)] for dx in range(16)]
        self.assertEqual(rows, expected)

    def test_inverted_votes_and_correct_pair_semantics(self):
        rng = random.Random(7)
        keys = attack.random_keys(rng)
        pairs = attack.generate_pairs(1000, keys, rng)
        filtered = attack.filtered_pairs(pairs)
        for b in (4, 8):
            direct = ([attack.score_fragment(filtered, k, 0) for k in range(16)] if b == 4
                      else [attack.score_pair(filtered, k >> 4, k & 15) for k in range(256)])
            self.assertEqual(attack.score_all_inverted(filtered, b), direct)
        target = ((keys[4] >> 8) & 15) * 16 + (keys[4] & 15)
        self.assertEqual(attack.score_all_inverted(filtered)[target], attack.correct_pairs(pairs, keys))
        self.assertGreaterEqual(attack.score_fragment(filtered, keys[4] & 15, 0),
                                attack.correct_pairs(pairs, keys))

    def test_grover_formula(self):
        for b, solutions in ((4, [3]), (8, [99]), (4, [2, 5]), (4, [])):
            for iterations in (0, 1, 3, 12):
                angle = math.asin(math.sqrt(len(solutions) / (1 << b)))
                self.assertAlmostEqual(
                    attack.grover_probability([0] * (1 << b), solutions, iterations),
                    math.sin((2 * iterations + 1) * angle) ** 2)

    def test_summary_rejects_invalid_configuration(self):
        for args in ((0, 1, [7], 4), (100, 1, [7], 5),
                     (100, 2, [7], 4), (100, 0, [], 4)):
            with self.assertRaises(ValueError):
                attack.summarize(*args)


class OracleTests(unittest.TestCase):
    def test_inverse_sbox_gate_sequence(self):
        circuit = Circuit(9)
        apply_inv_sbox(circuit, list(range(4)), list(range(4, 8)), [8])
        for value in range(16):
            for output in (0, 5, 15):
                state = value | (output << 4)
                self.assertEqual(circuit.apply_basis(state),
                                 value | ((output ^ attack.INV_SBOX[value]) << 4))
        self.assertEqual(circuit.resources()["toffoli"], 26)

    def test_controlled_increment_exhaustively(self):
        for m in range(1, 9):
            circuit = Circuit(2 * m + 1)
            counter = list(range(m))
            increment(circuit, counter, m, list(range(m + 1, 2 * m + 1)))
            for flag in (0, 1):
                for value in range(1 << m):
                    state = value | (flag << m)
                    expected = ((value + flag) % (1 << m)) | (flag << m)
                    self.assertEqual(circuit.apply_basis(state), expected)
                    self.assertEqual(circuit.inverse().apply_basis(expected), state)

    def test_comparator_exhaustively(self):
        for m in range(1, 6):
            for theta in range((1 << m) + 2):
                circuit = Circuit(2 * m + 1)
                compare_ge(circuit, list(range(m)), m, theta,
                           list(range(m + 1, 2 * m + 1)))
                for value in range(1 << m):
                    for result in (0, 1):
                        self.assertEqual(circuit.apply_basis(value | (result << m)),
                                         value | ((result ^ (value >= theta)) << m))

    def test_score_and_clean_oracle_for_every_candidate(self):
        pairs = [(0, 0, 0x1234, 0x1731), (0, 0, 0xA23D, 0xAF32),
                 (0, 0, 0x0123, 0x0D2C)]
        for b in (4, 8):
            score_circuit, registers = build_score(pairs, b=b)
            for theta in (0, 1, 2, 3, 4):
                oracle, registers = build_oracle(pairs, theta, b=b)
                result_bit = registers["r"][0]
                for k in range(1 << b):
                    score = (attack.score_fragment(pairs, k, 0) if b == 4
                             else attack.score_pair(pairs, k >> 4, k & 15))
                    self.assertEqual(score_circuit.apply_basis(k), k | (score << registers["c"][0]))
                    for result in (0, 1):
                        self.assertEqual(oracle.apply_basis(k | (result << result_bit)),
                                         k | ((result ^ (score >= theta)) << result_bit))

    def test_counter_rejects_overflow(self):
        with self.assertRaises(ValueError):
            build_score([(0, 0, 0, 3)] * 4, m=2)

    def test_qiskit_phase_and_uncomputation(self):
        try:
            import numpy as np
            from qiskit import QuantumCircuit
            from qiskit.quantum_info import Statevector
        except ImportError:
            self.skipTest("Optional Qiskit dependency is unavailable")
        pairs = [(0, 0, 0x1234, 0x1731)]
        oracle, registers = build_oracle(pairs, theta=1)
        qc = QuantumCircuit(oracle.num_qubits)
        qc.h(registers["k"])
        result = registers["r"][0]
        qc.x(result)
        qc.h(result)
        qc.compose(oracle.to_qiskit(), inplace=True)
        expected = np.zeros(1 << qc.num_qubits, dtype=complex)
        for k in range(16):
            sign = (-1) ** (attack.score_fragment(pairs, k, 0) >= 1)
            expected[k] = sign / math.sqrt(32)
            expected[k | (1 << result)] = -sign / math.sqrt(32)
        np.testing.assert_allclose(Statevector.from_instruction(qc).data, expected, atol=1e-12)
        qiskit_circuit = oracle.to_qiskit()
        self.assertEqual(qiskit_circuit.depth(), oracle.resources()["depth"])
        self.assertEqual(qiskit_circuit.count_ops()["ccx"], oracle.resources()["toffoli"])


if __name__ == "__main__":
    unittest.main()
