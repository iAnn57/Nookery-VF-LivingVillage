"""Lecteur RARC (JKernel archive) + decompression Yaz0."""
import struct

def yaz0(data):
    if data[:4] != b'Yaz0': return data
    size = struct.unpack('>I', data[4:8])[0]
    out = bytearray(); src = 16
    while len(out) < size:
        code = data[src]; src += 1
        for bit in range(8):
            if len(out) >= size: break
            if code & (0x80 >> bit):
                out.append(data[src]); src += 1
            else:
                b1, b2 = data[src], data[src+1]; src += 2
                dist = ((b1 & 0xF) << 8 | b2) + 1
                n = b1 >> 4
                if n == 0: n = data[src] + 0x12; src += 1
                else: n += 2
                for _ in range(n): out.append(out[-dist])
    return bytes(out)

def rarc(data):
    """Renvoie {chemin: bytes}."""
    data = yaz0(data)
    assert data[:4] == b'RARC', data[:4]
    data_off = struct.unpack('>I', data[0xC:0x10])[0] + 0x20
    nnodes, node_off, nent, ent_off, _, str_off = struct.unpack('>6I', data[0x20:0x38])
    node_off += 0x20; ent_off += 0x20; str_off += 0x20
    def s(o):
        e = data.index(b'\0', str_off + o); return data[str_off+o:e].decode('shift_jis', 'replace')
    nodes = [struct.unpack('>4sIHHI', data[node_off+i*16:node_off+i*16+16]) for i in range(nnodes)]
    out = {}
    def walk(ni, prefix):
        _, nameo, _, cnt, first = nodes[ni]
        for k in range(first, first + cnt):
            fid, _, flags, _, nmo, doff, size = struct.unpack('>HHBBHII', data[ent_off+k*20:ent_off+k*20+16])
            nm = s(nmo)
            if nm in ('.', '..'): continue
            if flags & 0x02: walk(doff, prefix + nm + '/')
            else: out[prefix + nm] = data[data_off+doff:data_off+doff+size]
    walk(0, '')
    return out
