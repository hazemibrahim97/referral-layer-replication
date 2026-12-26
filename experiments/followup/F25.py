import random
rng = random.Random(20260822)
for a, m, n, u, k, z in (('B', 219, 1472, 1245 / 1472, 8, 1), ('C', 1783, 2196, 390 / 2196, 30, 2)):
    p = m / n
    D = []
    for _ in range(20000):
        x = sum((rng.random() < k / 40 for _ in range(40))) / 40
        y = sum((rng.random() < z / 40 for _ in range(40))) / 40
        D.append(p + u * max(x - y, 0))
    D.sort()
    print(a, 'net %.1f [%.1f, %.1f]' % (100 * (p + u * (k - z) / 40), 100 * D[500], 100 * D[-501]))
