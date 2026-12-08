"""Cross-check the accelerated data path and independent-search protocol."""
import math
import random
import unittest

try:
    import qiskit_experiments as exp
except ImportError:
    exp = None

import differential_attack as attack


@unittest.skipIf(exp is None, 'Qiskit and NumPy are required for this campaign')
class CampaignTests(unittest.TestCase):
    def test_vectorized_cipher_against_reference(self):
        for seed in (1, 7, 19):
            rng = random.Random(seed)
            keys = attack.random_keys(rng)
            ciphertext, rounds = exp.cipher_arrays(keys)
            for p in [0, 65535] + [rng.getrandbits(16) for _ in range(64)]:
                self.assertEqual(int(ciphertext[p]), attack.encrypt(p, keys))
                self.assertEqual(int(rounds[2][p]), attack.rounds_three(p, keys))

    def test_accelerated_trial_preserves_seed_and_prefix(self):
        for seed in (1, 7):
            keys, pairs, rounds = exp.dataset(seed, 1000)
            accelerated = exp.trial(seed, 1000, keys, pairs, rounds)
            reference = attack.trial_b4(seed, 1000)
            for field in accelerated:
                self.assertEqual(accelerated[field], reference[field], field)

    def test_marked_and_unmarked_target_probability(self):
        scores = list(range(16))
        for theta in (0, 13, 14, 16):
            for target in (0, 15):
                result = exp.isolated_search(scores, theta, target, shots=32, seed=9)
                m = sum(score >= theta for score in scores)
                if m in (0, 16):
                    expected = 1 / 16
                else:
                    total = math.sin(7 * math.asin(math.sqrt(m / 16))) ** 2
                    expected = total / m if target >= theta else (1-total)/(16-m)
                self.assertAlmostEqual(result['target_probability'], expected)
                self.assertEqual(sum(result['counts'].values()), 32)


if __name__ == '__main__':
    unittest.main()
