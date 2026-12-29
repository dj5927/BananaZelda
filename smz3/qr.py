"""QR codes (byte mode, level M, versions 1-10): enough for a link, with no library."""
_EC = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
       6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
       10: (26, [(4, 43), (1, 44)])}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
          9: [6, 26, 46], 10: [6, 28, 50]}
_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x = _x << 1 ^ (0x11D if _x & 0x80 else 0)
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return _EXP[_LOG[a] + _LOG[b]] if a and b else 0


def _ecc(data, n):
    gen = [1]
    for i in range(n):
        gen = [_mul(g, _EXP[i]) ^ h for g, h in zip(gen + [0], [0] + gen)]
    gen = gen[::-1]         # highest power first
    rem = list(data) + [0] * n
    for i in range(len(data)):
        k = rem[i]
        if k:
            for j in range(n + 1):
                rem[i + j] ^= _mul(gen[j], k)
    return rem[-n:]


_MASKS = [lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3,
          lambda r, c: (r // 2 + c // 3) % 2, lambda r, c: r * c % 2 + r * c % 3,
          lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2]


def _bch(value, poly, bits):
    v = value << bits
    for i in range(v.bit_length() - 1, bits - 1, -1):
        if v >> i & 1:
            v ^= poly << (i - bits)
    return value << bits | v


def encode(text):
    """-> rows of 0/1, without the quiet border"""
    data = text.encode()
    for ver in range(1, 11):
        n, groups = _EC[ver]
        cap = sum(k * size for k, size in groups)
        head = 4 + (8 if ver < 10 else 16)
        if head + len(data) * 8 <= cap * 8:
            break
    else:
        raise ValueError("too long for a code")
    bits = "0100" + format(len(data), "0%db" % (head - 4)) + "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, cap * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [(0xEC, 0x11)[i % 2] for i in range(cap - len(words))]
    blocks, at = [], 0
    for k, size in groups:
        for _ in range(k):
            blocks.append(words[at:at + size])
            at += size
    eccs = [_ecc(b, n) for b in blocks]
    out = [b[i] for i in range(max(map(len, blocks))) for b in blocks if i < len(b)]
    out += [e[i] for i in range(n) for e in eccs]
    stream = "".join(format(w, "08b") for w in out)
    size = 17 + 4 * ver
    m = [[None] * size for _ in range(size)]

    def box(r, c, pattern):
        for i, row in enumerate(pattern):
            for j, v in enumerate(row):
                if 0 <= r + i < size and 0 <= c + j < size:
                    m[r + i][c + j] = v
    finder = [[1 if max(abs(i - 4), abs(j - 4)) in (0, 1, 3) else 0 for j in range(9)] for i in range(9)]
    for r, c in ((-1, -1), (-1, size - 8), (size - 8, -1)):
        box(r, c, finder)
    for r in _ALIGN[ver]:
        for c in _ALIGN[ver]:
            if m[r][c] is None:
                box(r - 2, c - 2, [[1 if max(abs(i - 2), abs(j - 2)) != 1 else 0 for j in range(5)] for i in range(5)])
    for i in range(8, size - 8):
        m[6][i] = m[i][6] = (i + 1) % 2
    fmt = [(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)]
    fmt2 = [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]
    for r, c in fmt + fmt2:
        m[r][c] = 0
    m[size - 8][8] = 1
    if ver >= 7:
        v = _bch(ver, 0x1F25, 12)
        for i in range(18):
            m[i // 3][size - 11 + i % 3] = m[size - 11 + i % 3][i // 3] = v >> i & 1
    free = []
    c = size - 1
    up = True
    while c > 0:
        if c == 6:
            c -= 1
        for i in range(size):
            r = size - 1 - i if up else i
            free += [(r, k) for k in (c, c - 1) if m[r][k] is None]
        up = not up
        c -= 2
    best = None
    for mask in range(8):
        t = [row[:] for row in m]
        for i, (r, c) in enumerate(free):
            v = int(stream[i]) if i < len(stream) else 0
            t[r][c] = v ^ (_MASKS[mask](r, c) == 0)
        f = _bch(mask, 0x537, 10) ^ 0x5412      # level M is 00
        for i in range(15):
            b = f >> (14 - i) & 1
            for r, c in (fmt[i], fmt2[i]):
                t[r][c] = b
        score = 0
        for lines in (t, list(zip(*t))):
            for line in lines:
                s = "".join(map(str, map(int, line)))
                score += sum(40 for i in range(size - 10) if s[i:i + 11] in ("10111010000", "00001011101"))
                run = 1
                for i in range(1, size + 1):
                    if i < size and s[i] == s[i - 1]:
                        run += 1
                    else:
                        score += run - 2 if run >= 5 else 0
                        run = 1
        score += sum(3 for r in range(size - 1) for c in range(size - 1)
                     if t[r][c] == t[r][c + 1] == t[r + 1][c] == t[r + 1][c + 1])
        dark = sum(map(sum, t)) * 100 // (size * size)
        score += abs(dark - 50) // 5 * 10
        if best is None or score < best[0]:
            best = (score, t)
    return [[int(v) for v in row] for row in best[1]]
