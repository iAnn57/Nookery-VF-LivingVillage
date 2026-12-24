"""Conversion d'un message PAL (BMG, balises 0x80) vers le format US (codes 0x7F xx).

Regles, par ordre de priorite :
  1. Groupe 0x13 (variantes de texte, souvent masculin/feminin) : on garde UNE variante
     (separateur 0xFE). Type 0x14 = genre du joueur -> variante choisie par `genre` ('m' ou 'f').
     Autres types (accord avec un objet, un villageois...) -> 1re variante (masculin).
     Type 0x0A (metadonnees genre/article d'un nom, dans string.bin) -> supprime.
  2. Regles manuelles (OVERRIDES) pour les balises dont l'alignement automatique est ambigu.
  3. Correspondance exacte apprise (out_tag_stats.json, learn_tags.py) si fiable.
  4. Gabarit par (groupe, type) : prefixe US constant + n derniers octets d'arguments PAL.
  5. Sinon : balise supprimee (comptee dans les stats).
"""
import json, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from us_codes import SIZES

H = os.path.dirname(__file__)


def _args(tag):
    return tag[5:]


# (groupe, type) -> fonction(args) -> octets US
OVERRIDES = {
    (2, 0): lambda a: b'\x7f\x16' + a[:4],      # choix 2 chaines
    (2, 1): lambda a: b'\x7f\x17' + a[:6],      # choix 3 chaines
    (2, 2): lambda a: b'\x7f\x18' + a[:8],      # choix 4 chaines
    (2, 3): lambda a: b'\x7f\x79' + a[:10],     # choix 5 chaines
    (2, 4): lambda a: b'\x7f\x7a' + a[:12],     # choix 6 chaines
    (2, 5): lambda a: b'\x7f\x0f' + a[-2:],     # message suivant 0..5
    (2, 6): lambda a: b'\x7f\x10' + a[-2:],
    (2, 7): lambda a: b'\x7f\x11' + a[-2:],
    (2, 8): lambda a: b'\x7f\x12' + a[-2:],
    (2, 9): lambda a: b'\x7f\x77' + a[-2:],
    (2, 10): lambda a: b'\x7f\x78' + a[-2:],
    (1, 1): lambda a: b'\x7f\x00',              # fin de message
    (1, 2): lambda a: b'\x7f\x01',              # continuer
    (1, 3): lambda a: b'\x7f\x02',              # effacer la fenetre
    (1, 4): lambda a: b'\x7f\x03' + a[-1:],     # temps d'affichage curseur
    (5, 0): lambda a: b'\x7f\x04',              # attente bouton
    (4, 16): lambda a: b'\x7f\x75',             # majuscule (CAPITAL_LETTER)
    (4, 17): lambda a: b'\x7f\x74',             # supprimer l'article (CUT_ARTICLE)
    (1, 9): lambda a: b'\x7f\x52' + a[-1:],     # decalage de ligne
    (1, 10): lambda a: b'\x7f\x67' + a[-1:],    # espace de largeur donnee
    (1, 11): lambda a: b'\x7f\x58' + a[-1:],    # fin de message temporisee
    (5, 8): lambda a: b'\x7f\x53\x00',         # type de ligne (alignement) 0/1/2
    (5, 9): lambda a: b'\x7f\x53\x01',
    (5, 10): lambda a: b'\x7f\x53\x02',
    (5, 12): lambda a: b'\x7f\x60',
    (5, 13): lambda a: b'\x7f\x72',
    (5, 14): lambda a: b'\x7f\x73',
    (5, 15): lambda a: b'\x7f\x09\x03\x00\x01',
    (5, 17): lambda a: b'\x7f\x09\x04\x00\x01',
    (9, 0): lambda a: b'\x7f\x5d',              # voix off
    (9, 1): lambda a: b'\x7f\x5c',              # voix on
    (9, 2): lambda a: b'\x7f\x09\x01\x00\x04',
    (9, 3): lambda a: b'\x7f\x09\x07\x00\x01',
    (10, 0): lambda a: b'\x7f\x4b',             # humeur normale
    (10, 1): lambda a: b'\x7f\x4c',
    (10, 2): lambda a: b'\x7f\x4d',
    (10, 3): lambda a: b'\x7f\x4e',
    (10, 4): lambda a: b'\x7f\x4f',
    (10, 5): lambda a: b'\x7f\x61',             # humeur morose (GLOOMY)
    (10, 6): lambda a: b'\x7f\x51\x00',
    (10, 7): lambda a: b'\x7f\x51\x01',
    (10, 17): lambda a: b'\x7f\x5b',
    (10, 18): lambda a: b'\x7f\x57' + a[-2:],
    (10, 19): lambda a: b'\x7f\x56' + a[-2:],
}
# Familles regulieres (code de demo 7F 09 cible 00 valeur, sons systeme...)
for _t in range(0, 64):
    OVERRIDES.setdefault((6, _t), (lambda t: lambda a: b'\x7f\x09\x00\x00' + bytes([0xFF if t == 0 else t]))(_t))
for _t in range(5, 12):
    OVERRIDES.setdefault((9, _t), (lambda t: lambda a: b'\x7f\x09\x09\x00' + bytes([t - 4]))(_t))
for _t in range(8, 17):
    OVERRIDES.setdefault((10, _t), (lambda t: lambda a: b'\x7f\x59' + bytes([t - 8]))(_t))
for _t in range(0, 10):
    OVERRIDES.setdefault((8, _t), (lambda t: lambda a: bytes([0x7f, 0x41 + t]))(_t))
OVERRIDES[(8, 8)] = lambda a: b'\x7f\x08\x00\x00\xfe'
for _t, _v in {0: 1, 1: 2, 2: 3, 7: 0xD, 8: 0xA, 9: 0xB, 10: 0xC, 11: 0xE}.items():
    OVERRIDES[(7, _t)] = (lambda v: lambda a: b'\x7f\x09\x01\x00' + bytes([v]))(_v)
for _t in range(0, 5):
    OVERRIDES[(3, _t)] = (lambda t: lambda a: b'\x7f\x09\x02\x00' + bytes([t + 1]))(_t)
OVERRIDES[(3, 5)] = lambda a: b'\x7f\x09\x02\x00\x07'
OVERRIDES[(3, 6)] = lambda a: b'\x7f\x09\x08\x00' + a[-1:]


class TagMapper:
    def __init__(self, stats_path=os.path.join(H, 'out_tag_stats.json')):
        stats = json.load(open(stats_path))
        self.exact = {}
        bykey = defaultdict(list)
        for p, c in stats.items():
            pb = bytes.fromhex(p)
            ub, n = max(c.items(), key=lambda x: x[1])
            ub = bytes.fromhex(ub); tot = sum(c.values())
            if n >= 3 and n / tot >= 0.6:
                self.exact[pb] = ub
            if len(pb) >= 5:
                bykey[(pb[2], pb[4])].append((pb, ub, n))
        # gabarits : prefixe constant + k derniers octets d'arguments
        self.template = {}
        for key, rows in bykey.items():
            best = None
            for k in (0, 1, 2, 3, 4, 6, 8, 10, 12):
                prefixes = Counter()
                for pb, ub, n in rows:
                    a = _args(pb)
                    if k > len(a): continue
                    suffix = a[len(a) - k:] if k else b''
                    if k and not ub.endswith(suffix): continue
                    prefixes[ub[:len(ub) - k] if k else ub] += n
                if prefixes:
                    pre, score = prefixes.most_common(1)[0]
                    if best is None or score > best[0]:
                        best = (score, pre, k)
            if best:
                self.template[key] = (best[1], best[2])
        self.unknown = Counter(); self.used = Counter(); self.scale = 0
        # palette des couleurs de texte PAL (msg_color.bmc, section CLT1 : RGBA)
        self.palette = []
        pal_path = os.path.join(H, 'out_msg_color.bmc')
        if os.path.exists(pal_path):
            d = open(pal_path, 'rb').read(); o = d.find(b'CLT1')
            n = int.from_bytes(d[o + 8:o + 10], 'big')
            self.palette = [tuple(d[o + 12 + k * 4:o + 15 + k * 4]) for k in range(n)]

    def map_tag(self, tag):
        key = (tag[2], tag[4]) if len(tag) >= 5 else (tag[2], -1)
        if key in OVERRIDES:
            self.used['override'] += 1; return OVERRIDES[key](_args(tag))
        if tag in self.exact:
            self.used['exact'] += 1; return self.exact[tag]
        if key in self.template:
            pre, k = self.template[key]
            a = _args(tag)
            if k <= len(a):
                out = pre + (a[len(a) - k:] if k else b'')
                if len(out) >= 2 and out[1] < len(SIZES) and SIZES[out[1]] == len(out):
                    self.used['template'] += 1; return out
        self.unknown[key] += 1
        return b''


def convert(msg, mapper, genre='m'):
    """Couleur et taille de police PAL (balises 0xFF) : persistantes jusqu'a remise a zero.
    - courte portee (meme ligne) : SET_COLOR_CHAR (rgb + nb de caracteres) / SET_CHAR_SCALE par caractere,
      comme le fait la version US ;
    - portee multi-lignes : COLOR (rgb) et SET_LINE_SCALE repetes en debut de chaque ligne."""
    out = bytearray(); i = 0
    char_scale = 0          # echelle par caractere active (0 = aucune)
    line_color = None       # rgb repete a chaque ligne
    line_scale = None       # echelle repetee a chaque ligne
    default_rgb = mapper.palette[0] if mapper.palette else (0x32, 0x3C, 0x32)
    pending = False         # attributs de ligne a remettre avant le prochain caractere affiche
                            # (apres un eventuel effacement de page 7F02, qui les reinitialise)

    def flush():
        nonlocal pending
        if pending:
            if line_color is not None: out.extend((0x7F, 0x05) + tuple(line_color))
            if line_scale is not None: out.extend((0x7F, 0x5A, line_scale))
            pending = False
    while i < len(msg):
        c = msg[i]
        if c == 0x80 and i + 1 < len(msg) and msg[i + 1] >= 4:
            n = msg[i + 1]; tag = bytes(msg[i:i + n]); i += n
            if tag[2] == 0xFF and len(tag) >= 6 and tag[4] == 0:      # couleur (index palette PAL)
                idx = tag[-1]
                if line_color is not None:
                    line_color = None
                    out += bytes((0x7F, 0x05) + tuple(default_rgb))
                if idx != 0:
                    rgb = mapper.palette[idx] if idx < len(mapper.palette) else default_rgb
                    cnt, nl = _scan_until(msg, i, 0)
                    if nl or cnt > 255:
                        line_color = rgb; out += bytes((0x7F, 0x05) + tuple(rgb))
                    else:
                        out += bytes((0x7F, 0x50) + tuple(rgb) + (cnt,))
                    mapper.used['color'] += 1
                continue
            if tag[2] == 0xFF and len(tag) >= 7 and tag[4] == 1:      # echelle de police en %
                pct = tag[-1]
                v = 0 if pct == 100 else max(1, min(255, round(pct * 32 / 100)))
                if line_scale is not None:
                    line_scale = None; out += b'\x7f\x5a\x20'
                char_scale = 0
                if v:
                    cnt, nl = _scan_until(msg, i, 1)
                    if nl:
                        line_scale = v; out += bytes((0x7F, 0x5A, v))
                    else:
                        char_scale = v
                mapper.used['scale'] += 1
                continue
            if tag[2] == 0x13:
                typ = tag[4] if len(tag) > 4 else -1
                payload = tag[5:]
                if typ == 0x0A or not payload or 0xFE not in payload:
                    mapper.used['variant-drop'] += 1
                    continue
                parts = payload.split(b'\xfe')
                idx = 1 if (typ == 0x14 and genre == 'f' and len(parts) > 1) else 0
                if parts[idx]: flush()
                for ch in parts[idx]:
                    if char_scale and ch != 0x20: out += bytes((0x7F, 0x54, char_scale))
                    out.append(ch)
                mapper.used['variant'] += 1
                continue
            out += mapper.map_tag(tag)
        else:
            if c != 0xCD: flush()
            if char_scale and c not in (0xCD, 0x20):
                out += bytes((0x7F, 0x54, char_scale))
            out.append(c); i += 1
            if c == 0xCD and (line_color is not None or line_scale is not None):
                pending = True
    return bytes(out)


def _scan_until(msg, i, kind):
    """Compte les caracteres affiches jusqu'a la prochaine balise 0xFF de meme type (0 couleur, 1 echelle)
    et indique si un saut de ligne (0xCD) ou un changement de page intervient avant."""
    n = 0; nl = False
    while i < len(msg):
        if msg[i] == 0x80 and i + 1 < len(msg) and msg[i + 1] >= 4:
            L = msg[i + 1]
            if msg[i + 2] == 0xFF and msg[i + 4] == kind: break
            if msg[i + 2] == 0x13 and 0xFE in msg[i + 5:i + L]:
                n += len(msg[i + 5:i + L].split(b'\xfe')[0])
            if msg[i + 2] == 0x01 and msg[i + 4] in (1, 2, 3): nl = True   # fin / effacement
            i += L; continue
        if msg[i] == 0xCD: nl = True
        n += 1; i += 1
    return n, nl


# Groupe 4 : insertion de chaines (nom du joueur, date, chaines libres, objets...)
# Date/heure : 7 annee, 8 mois, 9 jour de la semaine, 10 jour, 11 heure, 12 minutes, 13 secondes.
# (Corrige le 2026-12-19 : 8/10 etaient inverses et 12 donnait am/pm -> "12:p.m. le decembre 19".)
_G4 = {0: 0x1A, 1: 0x1B, 2: 0x1C, 3: 0x2E, 4: 0x40, 5: 0x2F, 6: 0x71, 7: 0x1D, 8: 0x1E, 9: 0x1F,
       10: 0x20, 11: 0x21, 12: 0x22, 13: 0x23, 14: 0x30, 15: 0x22, 16: 0x75, 17: 0x74}
for _t in range(18, 28): _G4[_t] = _t + 18       # FREE0..9  -> 0x24..0x2D
for _t in range(28, 38): _G4[_t] = _t + 26       # FREE10..19 -> 0x36..0x3F
for _t in range(38, 43): _G4[_t] = _t + 11       # ITEM0..4  -> 0x31..0x35
for _t, _c in _G4.items():
    OVERRIDES[(4, _t)] = (lambda c: lambda a: bytes([0x7F, c]))(_c)


# Codes US sans affichage qui peuvent separer BUTTON de SET_SELECT_WINDOW.
_SANS_AFFICHAGE = {'SET_SELECT_STRING_2', 'SET_SELECT_STRING_3', 'SET_SELECT_STRING_4', 'SET_SELECT_STRING_5',
                   'SET_SELECT_STRING_6', 'SET_DEMO_ORDER_PLAYER', 'SET_DEMO_ORDER_NPC0', 'SET_DEMO_ORDER_NPC1',
                   'SET_DEMO_ORDER_NPC2', 'SET_DEMO_ORDER_QUEST', 'SET_NEXT_MESSAGE_F', 'SET_NEXT_MESSAGE_0',
                   'SET_NEXT_MESSAGE_1', 'SET_NEXT_MESSAGE_2', 'SET_NEXT_MESSAGE_3', 'SET_NEXT_MESSAGE_4',
                   'SET_NEXT_MESSAGE_5', 'SET_MESSAGE_CONTENTS_NORMAL', 'SET_MESSAGE_CONTENTS_ANGRY',
                   'SET_MESSAGE_CONTENTS_SAD', 'SET_MESSAGE_CONTENTS_FUN', 'SET_MESSAGE_CONTENTS_SLEEPY',
                   'SET_MESSAGE_CONTENTS_GLOOMY', 'SELECT_NO_B', 'SELECT_NO_B_CLOSE', 'ABLE_CANCEL', 'UNABLE_CANCEL'}


def bouton_avant_choix(b):
    """Le moteur PAL attend que le joueur ait fini de lire avant d'ouvrir la fenetre de choix ; le moteur US
    l'ouvre immediatement et compte sur un BUTTON (7F04) place juste avant SET_SELECT_WINDOW (7F0D), present dans
    tous les messages US. On l'ajoute quand le texte PAL converti ne l'a pas, sinon la fenetre de choix
    recouvre la question avant qu'on ait pu la lire."""
    from tokens import us_tokens
    from us_codes import NAMES
    t = us_tokens(b); out = bytearray()
    for i, (k, v) in enumerate(t):
        if k == 'C' and v[1] == 0x0D:
            j = i - 1; a_bouton = False
            while j >= 0:
                kk, vv = t[j]
                if kk == 'C' and vv[1] == 0x04: a_bouton = True; break
                if kk == 'T' and vv == 0xCD: j -= 1; continue          # retour a la ligne
                if kk == 'C' and vv[1] < len(NAMES) and NAMES[vv[1]] in _SANS_AFFICHAGE: j -= 1; continue
                break
            if not a_bouton: out += b'\x7f\x04'
        out += v if k == 'C' else bytes((v,))
    return bytes(out)


_ARTICLE_CASE = {'le': 'la', 'Le': 'La', 'au': 'à la', 'du': 'de la', 'des': 'des'}


def lopin_en_case(b):
    """"lopin" (VF officielle) -> "case", avec l'article accorde au feminin
    (le lopin -> la case, au -> a la, du -> de la). Les codes de controle et retours a la ligne entre
    l'article et le nom sont conserves."""
    import re
    from tokens import us_tokens
    from actext import CHARMAP
    enc = {v: k for k, v in sorted(CHARMAP.items(), reverse=True)}
    t = us_tokens(b)
    txt = ''.join('\n' if (k == 'T' and v == 0xCD) else ((CHARMAP.get(v) if len(CHARMAP.get(v, '')) == 1 else '\x02') if k == 'T' else '\x01')
                  for k, v in t)
    pat = re.compile(r"(?<![A-Za-zÀ-ÿ])(le|Le|au|du|des)([ \n\x01]*)lopin(s?)( entiers?)?(?![A-Za-zÀ-ÿ])")
    out = []; pos = 0
    for m in pat.finditer(txt):
        out += t[pos:m.start()]
        out += [('T', enc[c]) for c in _ARTICLE_CASE[m.group(1)]]
        out += t[m.start(2):m.end(2)]
        out += [('T', enc[c]) for c in 'case' + m.group(3)]
        if m.group(4):  # "des lopins entiers" -> "des cases entieres"
            out += [('T', enc[c]) for c in ' entière' + m.group(3)]
        pos = m.end()
    if not out:
        return b
    out += t[pos:]
    return b''.join(v if k == 'C' else bytes((v,)) for k, v in out)
