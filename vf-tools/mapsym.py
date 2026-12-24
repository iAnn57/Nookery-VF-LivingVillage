"""Symboles d'un .map CodeWarrior -> offsets dans le .rel decompresse (sections retrouvees par la taille)."""
import re, struct

LINE = re.compile(r'^\s+([0-9a-f]{8}) ([0-9a-f]{6,8}) ([0-9a-f]{8})\s+\d+ (\S+)\s+(\S.*?)\s*$')

def parse_map(text):
    secs = {}; cur = None
    for ln in text.splitlines():
        m = re.match(r'^(\S+) section layout', ln)
        if m: cur = m.group(1); secs[cur] = {}; continue
        m = LINE.match(ln)
        if m and cur:
            addr, size = int(m.group(1), 16), int(m.group(2), 16)
            secs[cur].setdefault(m.group(4), (addr, size, m.group(5).strip()))
    return secs

def rel_sections(rel):
    n, off = struct.unpack('>II', rel[0xC:0x14])
    return [(struct.unpack('>I', rel[off+i*8:off+i*8+4])[0] & ~1, struct.unpack('>I', rel[off+i*8+4:off+i*8+8])[0]) for i in range(n)]

class RelSyms:
    def __init__(self, rel, map_text):
        self.rel = rel; self.secs = parse_map(map_text); self.rs = rel_sections(rel)
        self.base = {}
        for name, syms in self.secs.items():
            if not syms: continue
            end = max(a + s for a, s, _ in syms.values())
            cands = [i for i, (o, sz) in enumerate(self.rs) if o and sz and 0 <= sz - end < 0x40]
            if len(cands) == 1: self.base[name] = self.rs[cands[0]][0]
    def find(self, sym, section='.data'):
        a, s, obj = self.secs[section][sym]
        return self.base[section] + a, s
    def get(self, sym, section='.data'):
        o, s = self.find(sym, section); return self.rel[o:o+s]

def rel_relocs(rel):
    """Relocations d'un .rel : {(section, offset): (module, section_cible, addend)} pour les relocs de type 1 (ADDR32)."""
    imp_off, imp_size = struct.unpack('>II', rel[0x28:0x30])
    out = {}
    for k in range(imp_size // 8):
        mod, off = struct.unpack('>II', rel[imp_off + k*8: imp_off + k*8 + 8])
        sec = 0; pos = 0
        while True:
            o, t, s, a = struct.unpack('>HBBI', rel[off:off+8]); off += 8
            if t == 203: break
            if t == 202: sec = s; pos = 0; continue
            pos += o
            if t == 201: continue
            if t == 1: out[(sec, pos)] = (mod, s, a)
    return out

def sym_section_index(rs, base):
    """Index de section du rel dont l'offset fichier vaut base."""
    return next(i for i, (o, sz) in enumerate(rs) if o == base)
