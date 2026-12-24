"""Formats texte : table US (offsets u32 de fin + data) et BMG PAL (MESGbmg1).
Decodage approximatif du jeu de caracteres AC (d'apres pc/src/acgc_game_text.cpp du port)."""
import re, struct, os

def _charmap():
    src = open(os.path.join(os.path.dirname(__file__), '_ref_acgc_game_text.cpp'), encoding='utf-8').read()
    consts = dict((k, int(v)) for k, v in re.findall(r'constexpr int (\w+) = (\d+);', src))
    body = src[src.index('ascii_map = {') + 13: src.index('};', src.index('ascii_map = {'))]
    vals = []
    for tok in re.findall(r"'(?:\\\\.|[^'])'|-?\w+", body):
        if tok.startswith("'"): vals.append(ord(tok[1:-1].encode().decode('unicode_escape')) if len(tok) > 3 else ord(tok[1]))
        elif tok in consts: vals.append(consts[tok])
        else: vals.append(int(tok, 0))
    m = {}
    for cp, g in enumerate(vals):
        if g >= 0: m.setdefault(g, chr(cp))
    up = [int(x) for x in re.search(r'uppercase = \{([^}]*)\}', src).group(1).replace('\n', '').split(',') if x.strip()]
    lo = [int(x) for x in re.search(r'lowercase = \{([^}]*)\}', src).group(1).replace('\n', '').split(',') if x.strip()]
    for i, g in enumerate(up):
        if g >= 0: m.setdefault(g, chr(0xC0 + i))
    for i, g in enumerate(lo):
        if g >= 0: m.setdefault(g, chr(0xE0 + i))
    m[0] = '¡'; m[1] = '¿'
    return m
CHARMAP = _charmap()

def decode(b, esc=0x7F):
    out = []; i = 0
    while i < len(b):
        c = b[i]
        if c == esc and i + 1 < len(b):
            out.append(f'<{b[i+1]:02X}>'); i += 2; continue
        if c == 0xCD: out.append('\n')
        else: out.append(CHARMAP.get(c, f'[{c:02X}]'))
        i += 1
    return ''.join(out)

def us_table(table, data):
    ends = struct.unpack(f'>{len(table)//4}I', table)
    # le tableau est rempli de zeros apres la derniere entree
    n = len(ends)
    while n > 1 and ends[n-1] == 0: n -= 1
    msgs = []; prev = 0
    for k in range(n):
        msgs.append(data[prev:ends[k]]); prev = ends[k]
    return msgs

def bmg(data):
    assert data[:8] == b'MESGbmg1'
    nsec = struct.unpack('>I', data[0xC:0x10])[0]; enc = data[0x10]
    off = 0x20; secs = {}
    for _ in range(nsec):
        mag = data[off:off+4].decode(); size = struct.unpack('>I', data[off+4:off+8])[0]
        secs[mag] = data[off:off+size]; off += size
    inf = secs['INF1']; n, esize = struct.unpack('>HH', inf[8:12])
    if 'DAT1' not in secs:  # taille INF1 parfois incoherente (string.bin) : on cherche la signature
        o = data.find(b'DAT1'); secs['DAT1'] = data[o:o+struct.unpack('>I', data[o+4:o+8])[0]]
    dat = secs['DAT1'][8:]
    offs = [struct.unpack('>I', inf[16+i*esize:20+i*esize])[0] for i in range(n)]
    msgs = []
    for k, o in enumerate(offs):
        nxt = sorted(x for x in offs if x > o)
        end = nxt[0] if nxt else len(dat)
        msgs.append(dat[o:end])
    return {'encoding': enc, 'sections': list(secs), 'esize': esize, 'msgs': msgs, 'offsets': offs}
