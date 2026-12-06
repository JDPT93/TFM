#!/usr/bin/env python3
import random
import math
import statistics

SBOX = [0xE, 0x4, 0xD, 0x1, 0x2, 0xF, 0xB, 0x8,
        0x3, 0xA, 0x6, 0xC, 0x5, 0x9, 0x0, 0x7]
INV_SBOX = [0] * 16
for _x, _y in enumerate(SBOX):
    INV_SBOX[_y] = _x

DELTA_P = 0x0B00
DELTA_U4 = 0x0606
ALLOWED = {0x3, 0x5, 0xC, 0xD, 0xE, 0xF}


def nibbles(x):
    return [(x >> (4 * i)) & 0xF for i in range(4)]


def join_nibbles(ns):
    return sum(ns[i] << (4 * i) for i in range(4))


def sbox_layer(x):
    return join_nibbles([SBOX[n] for n in nibbles(x)])


def inv_sbox_layer(x):
    return join_nibbles([INV_SBOX[n] for n in nibbles(x)])


def permute(x):
    out = 0
    for i in range(16):
        bit = (x >> i) & 1
        j = (i % 4) * 4 + (i // 4)
        out |= bit << j
    return out


def encrypt(pt, keys):
    state = pt
    for r in range(4):
        state ^= keys[r]
        state = sbox_layer(state)
        if r < 3:
            state = permute(state)
    return state ^ keys[4]


def random_keys(rng):
    return [rng.getrandbits(16) for _ in range(5)]


def generate_pairs(n, keys, rng):
    pairs = []
    for _ in range(n):
        p = rng.getrandbits(16)
        pp = p ^ DELTA_P
        pairs.append((p, pp, encrypt(p, keys), encrypt(pp, keys)))
    return pairs


def passes_filter(c, cp):
    d = c ^ cp
    n0, n1, n2, n3 = nibbles(d)
    return n1 == 0 and n3 == 0 and n2 in ALLOWED and n0 in ALLOWED


def filtered_pairs(pairs):
    return [(p, pp, c, cp) for p, pp, c, cp in pairs if passes_filter(c, cp)]


def score_fragment(pairs, k, frag):
    total = 0
    for _p, _pp, c, cp in pairs:
        cj = (c >> (4 * frag)) & 0xF
        cpj = (cp >> (4 * frag)) & 0xF
        u = INV_SBOX[cj ^ k]
        up = INV_SBOX[cpj ^ k]
        if (u ^ up) == 6:
            total += 1
    return total


def score_pair(pairs, k2, k4):
    total = 0
    for _p, _pp, c, cp in pairs:
        c2 = (c >> 8) & 0xF
        cp2 = (cp >> 8) & 0xF
        c4 = c & 0xF
        cp4 = cp & 0xF
        u2 = INV_SBOX[c2 ^ k2]
        up2 = INV_SBOX[cp2 ^ k2]
        u4 = INV_SBOX[c4 ^ k4]
        up4 = INV_SBOX[cp4 ^ k4]
        if (u2 ^ up2) == 6 and (u4 ^ up4) == 6:
            total += 1
    return total


def rounds_three(state, keys):
    for r in range(3):
        state ^= keys[r]
        state = sbox_layer(state)
        state = permute(state)
    return state


def correct_pairs(pairs, keys):
    count = 0
    for p, pp, _c, _cp in pairs:
        d = rounds_three(p, keys) ^ rounds_three(pp, keys)
        if d == DELTA_U4:
            count += 1
    return count


def trial_b4(seed, n):
    rng = random.Random(seed)
    keys = random_keys(rng)
    pairs = generate_pairs(n, keys, rng)
    fp = filtered_pairs(pairs)
    target = keys[4] & 0xF
    scores = [score_fragment(fp, k, 0) for k in range(16)]
    order = sorted(range(16), key=lambda k: scores[k], reverse=True)
    best = order[0]
    second = scores[order[1]] if len(order) > 1 else 0
    return {
        "seed": seed,
        "n": n,
        "n_filtered": len(fp),
        "target": target,
        "scores": scores,
        "best": best,
        "best_score": scores[best],
        "target_score": scores[target],
        "max_incorrect": max(scores[k] for k in range(16) if k != target),
        "second_score": second,
        "recovered": best == target,
        "correct_pairs": correct_pairs(pairs, keys),
    }


def trial_b8(seed, n):
    rng = random.Random(seed)
    keys = random_keys(rng)
    pairs = generate_pairs(n, keys, rng)
    fp = filtered_pairs(pairs)
    target2 = (keys[4] >> 8) & 0xF
    target4 = keys[4] & 0xF
    scores = [score_pair(fp, k2, k4) for k2 in range(16) for k4 in range(16)]
    target = target2 * 16 + target4
    order = sorted(range(256), key=lambda k: scores[k], reverse=True)
    best = order[0]
    return {
        "seed": seed,
        "n": n,
        "n_filtered": len(fp),
        "target": target,
        "scores": scores,
        "best": best,
        "best_score": scores[best],
        "target_score": scores[target],
        "max_incorrect": max(scores[k] for k in range(256) if k != target),
        "recovered": best == target,
        "correct_pairs": correct_pairs(pairs, keys),
    }


def anf(truth):
    a = truth[:]
    for i in range(4):
        for mask in range(16):
            if mask & (1 << i):
                a[mask] ^= a[mask ^ (1 << i)]
    return a


def sbox_inverse_anf():
    out = []
    for bit in range(4):
        truth = [((INV_SBOX[x] >> bit) & 1) for x in range(16)]
        out.append(anf(truth))
    return out


def sbox_gate_count():
    toffoli = 0
    cnot = 0
    xgates = 0
    depth = 0
    for coeffs in sbox_inverse_anf():
        bit_toffoli = 0
        bit_cnot = 0
        bit_x = 0
        for mask, coeff in enumerate(coeffs):
            if not coeff:
                continue
            d = bin(mask).count("1")
            if d == 0:
                bit_x += 1
            elif d == 1:
                bit_cnot += 1
            elif d == 2:
                bit_toffoli += 1
            else:
                bit_toffoli += 2 * d - 3
        toffoli += bit_toffoli
        cnot += bit_cnot
        xgates += bit_x
        depth = max(depth, bit_toffoli + bit_cnot + bit_x)
    return toffoli, cnot, xgates, depth


def oracle_resources(n_filtered, m, gate_model=None):
    if gate_model is None:
        gate_model = sbox_gate_count()
    ts, cs, xs, ds = gate_model
    t_eq = 5
    c_eq = 0
    x_eq = 2
    t_inc = (m - 1) ** 2
    c_inc = 1
    t_cmp = m
    c_cmp = 2 * m
    x_cmp = 2 * m
    t_pair = 4 * ts + 2 * t_eq + t_inc
    c_pair = 4 * cs + 2 * c_eq + 1 + 4 + c_inc
    x_pair = 4 * xs + 2 * x_eq
    t_total = 2 * n_filtered * t_pair + t_cmp
    c_total = 2 * n_filtered * c_pair + c_cmp
    x_total = 2 * n_filtered * x_pair + x_cmp
    d_pair = 4 * ds + 2 * t_eq + (m - 1) + 5
    depth = 2 * n_filtered * d_pair + t_cmp
    return {
        "toffoli": t_total,
        "cnot": c_total,
        "x": x_total,
        "depth": depth,
        "t_pair": t_pair,
        "c_pair": c_pair,
    }


def grover_probability(scores, marked, iterations):
    n = len(scores)
    amp = [1.0 / math.sqrt(n)] * n
    for _ in range(iterations):
        for k in marked:
            amp[k] = -amp[k]
        mean = sum(amp) / n
        amp = [2 * mean - a for a in amp]
    return sum(abs(amp[k]) ** 2 for k in marked)


def summarize_b4(n, trials, seeds):
    data = [trial_b4(s, n) for s in seeds]
    nf = [d["n_filtered"] for d in data]
    cp = [d["correct_pairs"] for d in data]
    ts = [d["target_score"] for d in data]
    mi = [d["max_incorrect"] for d in data]
    rec = sum(d["recovered"] for d in data)
    margins = [d["target_score"] - d["max_incorrect"] for d in data]
    thresholds = [(d["target_score"] + d["max_incorrect"]) // 2 for d in data]
    probs = []
    for d, theta in zip(data, thresholds):
        marked = [k for k, s in enumerate(d["scores"]) if s >= theta]
        t = max(1, int(math.floor(math.pi / 4 * math.sqrt(16 / max(1, len(marked))))))
        probs.append((len(marked), t, grover_probability(d["scores"], marked, t)))
    return {
        "n": n,
        "trials": trials,
        "n_filtered_mean": statistics.mean(nf),
        "n_filtered_min": min(nf),
        "n_filtered_max": max(nf),
        "correct_pairs_mean": statistics.mean(cp),
        "target_score_mean": statistics.mean(ts),
        "target_score_min": min(ts),
        "target_score_max": max(ts),
        "max_incorrect_mean": statistics.mean(mi),
        "max_incorrect_max": max(mi),
        "margin_mean": statistics.mean(margins),
        "margin_min": min(margins),
        "recovered": rec,
        "recovery_rate": rec / trials,
        "m_min": max(1, math.ceil(math.log2(max(nf) + 1))),
        "grover_solutions_mean": statistics.mean(p[0] for p in probs),
        "grover_iterations_mean": statistics.mean(p[1] for p in probs),
        "grover_prob_mean": statistics.mean(p[2] for p in probs),
        "grover_prob_min": min(p[2] for p in probs),
    }


def summarize_b8(n, trials, seeds):
    data = [trial_b8(s, n) for s in seeds]
    nf = [d["n_filtered"] for d in data]
    cp = [d["correct_pairs"] for d in data]
    ts = [d["target_score"] for d in data]
    mi = [d["max_incorrect"] for d in data]
    rec = sum(d["recovered"] for d in data)
    return {
        "n": n,
        "trials": trials,
        "n_filtered_mean": statistics.mean(nf),
        "correct_pairs_mean": statistics.mean(cp),
        "target_score_mean": statistics.mean(ts),
        "max_incorrect_mean": statistics.mean(mi),
        "max_incorrect_max": max(mi),
        "recovered": rec,
        "recovery_rate": rec / trials,
        "m_min": max(1, math.ceil(math.log2(max(nf) + 1))),
    }


def distribution_b4(n, seeds):
    correct_scores = []
    incorrect_scores = []
    for s in seeds:
        d = trial_b4(s, n)
        correct_scores.append(d["target_score"])
        incorrect_scores.extend(v for k, v in enumerate(d["scores"]) if k != d["target"])
    bins = [(0, 20), (21, 40), (41, 60), (61, 80), (81, 100), (101, 120), (121, 140), (141, 180)]
    hist_c = []
    hist_i = []
    for lo, hi in bins:
        hist_c.append(sum(1 for v in correct_scores if lo <= v <= hi))
        hist_i.append(sum(1 for v in incorrect_scores if lo <= v <= hi))
    return {
        "correct_scores": correct_scores,
        "incorrect_scores": incorrect_scores,
        "bins": bins,
        "hist_correct": hist_c,
        "hist_incorrect": hist_i,
        "incorrect_mean": statistics.mean(incorrect_scores),
        "incorrect_max": max(incorrect_scores),
        "incorrect_p99": sorted(incorrect_scores)[int(0.99 * len(incorrect_scores))],
    }


def main():
    seeds = list(range(1, 31))
    gate = sbox_gate_count()
    print("SBOX_GATE_MODEL", gate)
    for n in (1000, 5000):
        print("B4", summarize_b4(n, len(seeds), seeds))
    for n in (1000, 5000):
        print("B8", summarize_b8(n, len(seeds), seeds))
    dist = distribution_b4(5000, seeds)
    print("DIST_B4_5000", {k: v for k, v in dist.items() if k not in ("correct_scores", "incorrect_scores")})
    print("CORRECT_SCORES", dist["correct_scores"])
    # N' de las configuraciones de tab:eval-recursos: 32 es el redondeo de
    # Np=31,6 para N=1000, 161 la media empirica y 185 el maximo observado.
    print("RESOURCES_N1000_M6", oracle_resources(32, 6, gate))
    print("RESOURCES_N5000_M8", oracle_resources(161, 8, gate))
    print("RESOURCES_MAX_M8", oracle_resources(185, 8, gate))
    print("DIRECT_B4", trial_b4(7, 5000))
    print("DIRECT_B8", trial_b8(7, 5000))


if __name__ == "__main__":
    main()
