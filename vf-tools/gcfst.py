"""Lecture seule d'une image disque GameCube (ISO/GCM) : en-tete, FST, extraction."""
import struct, sys, os

class GCDisc:
    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        h = self.read(0, 0x440)
        self.game_id = h[0:6].decode('ascii')
        self.disc_no = h[6]; self.revision = h[7]
        self.name = h[0x20:0x60].split(b'\0')[0].decode('ascii', 'replace')
        self.dol_off, self.fst_off, self.fst_size = struct.unpack('>III', h[0x420:0x42C])
        self._parse_fst()

    def read(self, off, size):
        self.f.seek(off); return self.f.read(size)

    def _parse_fst(self):
        fst = self.read(self.fst_off, self.fst_size)
        n = struct.unpack('>I', fst[8:12])[0]
        strtab = n * 12
        ents = [struct.unpack('>III', fst[i*12:i*12+12]) for i in range(n)]
        def name(i):
            o = strtab + (ents[i][0] & 0xFFFFFF); e = fst.index(b'\0', o)
            return fst[o:e].decode('shift_jis', 'replace')
        self.files = {}  # path -> (offset, size)
        stack = [(n, '')]
        i = 1
        while i < n:
            while stack and i >= stack[-1][0]: stack.pop()
            flags_name, a, b = ents[i]
            nm = name(i); prefix = stack[-1][1] if stack else ''
            if flags_name >> 24:
                stack.append((b, prefix + nm + '/'))
            else:
                self.files[prefix + nm] = (a, b)
            i += 1

    def dol(self):
        hdr = self.read(self.dol_off, 0x100)
        offs = struct.unpack('>18I', hdr[0:72]); sizes = struct.unpack('>18I', hdr[0x90:0xD8])
        size = max(o + s for o, s in zip(offs, sizes))
        return self.read(self.dol_off, size)

    def get(self, path):
        o, s = self.files[path]; return self.read(o, s)

if __name__ == "__main__" and len(sys.argv) == 2:
    d = GCDisc(sys.argv[1])
    print(f'ID={d.game_id} disc={d.disc_no} rev={d.revision} name={d.name}')
    for p, (o, s) in sorted(d.files.items()):
        print(f'{s:10d}  {p}')


class TGC:
    """Image GCM embarquee (.tgc) dans le disque PAL multilingue."""
    def __init__(self, disc, path):
        self.disc = disc; self.base, self.size = disc.files[path]
        h = disc.read(self.base, 0x38)
        (magic, _, hdr, _, fst_off, fst_size, _, dol_off, dol_size,
         fa_real, _, _, _, fa_virt) = struct.unpack('>14I', h)
        assert magic == 0xAE0F38A2
        self.hdr = hdr; self.fst_off = fst_off; self.fst_size = fst_size
        self.dol_off = dol_off; self.dol_size = dol_size
        self.delta = fa_real - fa_virt
        dh = disc.read(self.base + hdr, 0x60)
        self.game_id = dh[0:6].decode(); self.revision = dh[7]
        fst = disc.read(self.base + fst_off, fst_size)
        n = struct.unpack('>I', fst[8:12])[0]; strtab = n * 12
        ents = [struct.unpack('>III', fst[i*12:i*12+12]) for i in range(n)]
        def name(i):
            o = strtab + (ents[i][0] & 0xFFFFFF); e = fst.index(b'\0', o)
            return fst[o:e].decode('shift_jis', 'replace')
        self.files = {}; stack = [(n, '')]
        for i in range(1, n):
            while stack and i >= stack[-1][0]: stack.pop()
            fn, a, b = ents[i]; pre = stack[-1][1] if stack else ''
            if fn >> 24: stack.append((b, pre + name(i) + '/'))
            else: self.files[pre + name(i)] = (a + self.delta, b)

    def get(self, path):
        o, s = self.files[path]; return self.disc.read(self.base + o, s)

    def dol(self):
        return self.disc.read(self.base + self.dol_off, self.dol_size)


def open_pal(path, lang='Frn'):
    d = GCDisc(path)
    return TGC(d, f'tgc/forest_{lang}_Final_PAL50.tgc')

if __name__ == '__main__' and len(sys.argv) > 2:
    t = open_pal(sys.argv[1], sys.argv[2])
    print(f'TGC {sys.argv[2]}: ID={t.game_id} rev={t.revision} dol={t.dol_size}')
    for p, (o, s) in sorted(t.files.items()):
        print(f'{s:10d}  {p}')
