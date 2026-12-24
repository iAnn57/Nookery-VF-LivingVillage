"""Decoupage en jetons : US (0x7F code + args, tailles us_codes) et PAL (0x80 len groupe 00 type args)."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from us_codes import SIZES, NAMES

def us_tokens(b):
    out = []; i = 0
    while i < len(b):
        if b[i] == 0x7F and i + 1 < len(b):
            c = b[i+1]; n = SIZES[c] if c < len(SIZES) else 2
            out.append(('C', bytes(b[i:i+n]))); i += n
        else:
            out.append(('T', b[i])); i += 1
    return out

def pal_tokens(b):
    out = []; i = 0
    while i < len(b):
        if b[i] == 0x80 and i + 1 < len(b) and b[i+1] >= 4:
            n = b[i+1]; out.append(('C', bytes(b[i:i+n]))); i += n
        else:
            out.append(('T', b[i])); i += 1
    return out

def pal_key(tag):  # (groupe, type)
    return (tag[2], tag[4]) if len(tag) >= 5 else (tag[2], -1)
