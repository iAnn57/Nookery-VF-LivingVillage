import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from gcfst import GCDisc, open_pal
from rarc import rarc, yaz0
ROM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rom')  # les deux ISO vont ici
def usa(): return GCDisc(os.path.join(ROM, 'Animal Crossing (USA, Canada).iso'))
def pal(lang='Frn'):
    return open_pal(os.path.join(ROM, 'Animal Crossing (Europe) (EnFrDeEsIt).iso'), lang)
