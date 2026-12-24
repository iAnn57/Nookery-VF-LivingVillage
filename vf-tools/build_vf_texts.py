"""Textes codes en dur du port -> vf-data/textes.bin (lu par pc/src/acgc_vf.cpp).

Source : la traduction officielle du foresta.rel PAL francais, retrouvee par (objet, symbole) dans foresta.map,
les pointeurs etant suivis via les relocations du rel. Quand le PAL n'a pas l'equivalent, une traduction
manuelle (MANUEL) coherente avec le vocabulaire de la VF officielle.

Format : suite de [u16 LE longueur cle][cle ascii][u16 LE longueur][octets dans le jeu de caracteres du jeu].
Une cle "xxx@pos" contient deux flottants little-endian (positions PAL).
"""
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import pal, yaz0
from mapsym import rel_sections, rel_relocs
from actext import CHARMAP, decode

H = os.path.dirname(os.path.abspath(__file__))
_ENC = {v: k for k, v in sorted(CHARMAP.items(), reverse=True)}


def enc(s):
    """Texte -> octets du jeu ([XX] = octet brut)."""
    out = bytearray(); i = 0
    while i < len(s):
        m = re.match(r'\[([0-9A-F]{2})\]', s[i:])
        if m: out.append(int(m.group(1), 16)); i += 4; continue
        out.append(_ENC[s[i]]); i += 1
    return bytes(out)


# Traductions manuelles (pas d'equivalent dans le PAL, ou texte PAL trop long pour le tampon US).
MANUEL = {
    # menu objet : libelles limites a 16 caracteres (mTG_TAG_STR_LEN)
    'm_tag_ovl/mTG_tag_word_tegamiwokaku': 'Ecrire lettre',
    'm_tag_ovl/mTG_tag_word_nw_cover': 'Imprimer murs',
    'm_tag_ovl/mTG_tag_word_nw_put_wear': 'Poser vêtement',
    'm_tag_ovl/mTG_tag_word_nw_put_umbrella': 'Poser parapluie',
    'm_tag_ovl/mTG_tag_word_nw_st_wear': 'Créer vêtement',
    'm_tag_ovl/mTG_tag_word_nw_st_umbrella': 'Créer parapluie',
    # etiquettes de lettres (le PAL compose ces titres autrement)
    'm_tag_ovl/postoffice_str': 'la poste',
    'm_tag_ovl/mother_str': 'maman',
    'm_tag_ovl/str_title0': 'à:[D3]',
    'm_tag_ovl/str_title1': 'de:[D3]',
    'm_tag_ovl/str_title2': '',
    'm_tag_ovl/str_title3': 'pour:[D3]',
    'm_tag_ovl/str_title4': '',
    # confirmation de fin d'edition
    'm_editEndChk_ovl/mEE_str_data0': 'Oui',
    'm_editEndChk_ovl/mEE_str_data1': 'Réécrire',
    'm_editEndChk_ovl/mEE_str_data2': 'Jeter',
    'ac_npc_p_sel2/new_player_str': 'Nouveau',
    'm_needlework/name': 'sans titre',
}

# (cle, objet PAL, symbole PAL (prefixe pour une statique locale "nom$NNN"), capacite max ou None)
SIMPLES = [
    ('m_tag_ovl/str_omikuji', 'm_tag_ovl.o', 'str_omikuji', 16),
    ('m_tag_ovl/str_happy_room', 'm_tag_ovl.o', 'str_happy_room', 16),
    ('m_tag_ovl/str_otodokemono', 'm_tag_ovl.o', 'str_otodokemono', 16),
    ('m_tag_ovl/str_otegami', 'm_tag_ovl.o', 'str_otegami', 16),
    ('m_tag_ovl/mTG_tag_str_suteruno', 'm_tag_ovl.o', 'mTG_tag_str_suteruno', 16),
    ('m_tag_ovl/mTG_tag_str_put_chk1', 'm_tag_ovl.o', 'mTG_tag_str_put_chk1', 16),
    ('m_tag_ovl/mTG_tag_str_put_chk2', 'm_tag_ovl.o', 'mTG_tag_str_put_chk2', 16),
    ('m_tag_ovl/present_str', 'm_tag_ovl.o', 'present_str', 7),
    ('m_map_ovl/akiya_str', 'm_map_ovl.o', 'akiya_str', 8),
    ('m_cpwarning_ovl/mCW_mes0', 'm_cpwarning_ovl.o', 'mCW_mes0', None),
    ('m_cpwarning_ovl/mCW_mes1', 'm_cpwarning_ovl.o', 'mCW_mes1', None),
    ('m_cpwarning_ovl/mCW_yes_mes', 'm_cpwarning_ovl.o', 'mCW_yes_mes', None),
    ('m_cpwarning_ovl/mCW_no_mes', 'm_cpwarning_ovl.o', 'mCW_no_mes', None),
    ('m_mscore_ovl/mMS_str_title', 'm_mscore_ovl.o', 'mMS_str_title', None),
    ('m_mscore_ovl/mMS_str_ok', 'm_mscore_ovl.o', 'mMS_str_ok', None),
    ('m_mscore_ovl/mMS_str_cancel', 'm_mscore_ovl.o', 'mMS_str_cancel', None),
    ('m_catalog_ovl/not_sell', 'm_catalog_ovl.o', 'not_sell', None),
    ('m_timeIn_ovl/str_line_adjust', 'm_timeIn_ovl.o', 'str_line_adjust', None),
    ('m_timeIn_ovl/str_line_ok', 'm_timeIn_ovl.o', 'str_line_ok', None),
    ('m_passwordChk_ovl/title_str', 'm_passwordChk_ovl.o', 'title_str', None),
    ('m_passwordMake_ovl/title_str', 'm_passwordMake_ovl.o', 'title_str', None),
    ('m_birthday_ovl/chr_table', 'm_birthday_ovl.o', 'chr_table', None),
    ('m_repay_ovl/kingaku_str', 'm_repay_ovl.o', 'kingaku_str', None),
    ('m_bank_ovl/kingaku_str', 'm_bank_ovl.o', 'kingaku_str', None),
    ('m_editEndChk_ovl/mEE_str_table', 'm_editEndChk_ovl.o', 'mEE_str_table', None),
    ('ac_quest_talk/uru_tuki', 'ac_quest_talk_island.o', 'uru_tuki', 16),
    ('ac_ev_yomise/new_player_str', 'ac_ev_yomise.o', 'new_player_str', 16),
    ('ac_ev_yomise/new_player_str2', 'ac_ev_yomise.o', 'new_player_str2', 16),
    ('m_item_name/unknown_item_str', 'm_item_name.o', 'unknown_item_str', 16),
    ('m_board_ovl/header_str', 'm_board_ovl.o', 'header_str', 8),
    ('m_board_ovl/footer_str', 'm_board_ovl.o', 'footer_str', 8),
]
HANIWA = ['mes_ikaga', 'mes_dono', 'mes_dono2', 'mes_oikura', 'mes_kasiko', 'mes_dorewo', 'mes_mou', 'mes_okane',
          'mes_maido', 'mes_tada', 'mes_tada2', 'mes_mise', 'mes_beru2', 'mes_beru']
LINE = re.compile(r'^\s+([0-9a-f]{8}) ([0-9a-f]{6,8}) ([0-9a-f]{8})\s+\d+ (\S+)\s+(\S.*?)\s*$')


class PalRel:
    def __init__(self, rel, map_text):
        self.rel = rel; self.rs = rel_sections(rel); self.rel_relocs = rel_relocs(rel)
        self.syms = {}   # (objet, symbole) -> (section, adresse, taille)
        secs = {}; cur = None
        for ln in map_text.splitlines():
            m = re.match(r'^(\S+) section layout', ln)
            if m: cur = m.group(1); continue
            m = LINE.match(ln)
            if m and cur:
                a, s = int(m.group(1), 16), int(m.group(2), 16)
                self.syms.setdefault((m.group(5).strip(), m.group(4)), (cur, a, s))
                secs[cur] = max(secs.get(cur, 0), a + s)
        # section du map -> index de section du rel (par la taille)
        self.idx = {}
        for name, end in secs.items():
            c = [i for i, (o, sz) in enumerate(self.rs) if o and sz and 0 <= sz - end < 0x40]
            if len(c) == 1: self.idx[name] = c[0]

    def find(self, obj, sym):
        hits = [(k, v) for k, v in self.syms.items() if k[0] == obj and (k[1] == sym or k[1].startswith(sym + '$'))]
        if not hits: return None
        sec, a, s = hits[0][1]
        if sec not in self.idx: return None
        return self.idx[sec], a, s

    def data(self, obj, sym):
        f = self.find(obj, sym)
        if not f: return None
        i, a, s = f
        o = self.rs[i][0] + a
        return self.rel[o:o + s]

    def ptr(self, sec_idx, addr):
        """Cible (section, adresse) du pointeur stocke a (sec_idx, addr), ou None (pointeur nul)."""
        r = self.rel_relocs.get((sec_idx, addr))
        return (r[1], r[2]) if r else None

    def raw(self, sec_idx, addr, n):
        o = self.rs[sec_idx][0] + addr
        return self.rel[o:o + n]


def main(out_dir):
    f = pal('Frn')
    P = PalRel(yaz0(f.get('foresta.rel.szs')), f.get('foresta.map').decode('latin-1'))
    recs = {}; notes = []

    def put(key, b, note=''):
        recs[key] = b
        notes.append(f'{key:45s} {decode(b)!r} {note}')

    def pos(key, x, y):
        recs[key + '@pos'] = struct.pack('<ff', x, y)

    # 1. menu objet : 73 libelles (str[28] dans le PAL, str[16] dans l'US)
    src = open(os.path.join(H, '..', 'Nookery-src', 'src', 'game', 'm_tag_ovl.c'), encoding='utf-8').read()
    for w in re.findall(r'static mTG_tag_word_c (\w+) = \{', src):
        k = 'm_tag_ovl/' + w
        if k in MANUEL: put(k, enc(MANUEL[k]), '(manuel)'); continue
        d = P.data('m_tag_ovl.o', w)
        if d is None: notes.append(f'{k:45s} ABSENT DU PAL'); continue
        t = d[:28].rstrip(b' ')
        if t == b'?' * len(t) or not t: continue
        if len(t) > 16: notes.append(f'{k:45s} TROP LONG {decode(t)!r}'); continue
        put(k, t)

    # 2. chaines simples
    for k, obj, sym, cap in SIMPLES:
        if k in MANUEL: continue
        d = P.data(obj, sym)
        if d is None: notes.append(f'{k:45s} ABSENT DU PAL'); continue
        if cap is not None and len(d) > cap:
            t = d.rstrip(b' ')
            if len(t) > cap: notes.append(f'{k:45s} TROP LONG {decode(d)!r}'); continue
            d = t
        put(k, d)
    for k, v in MANUEL.items():
        if k not in recs: put(k, enc(v), '(manuel)')

    # 3. haniwa (gyroide) : tampon de 22 octets
    for m in HANIWA:
        d = P.data('m_haniwa_ovl.o', m)
        if d is None: notes.append(f'm_haniwa_ovl/{m} ABSENT'); continue
        if len(d) > 22: notes.append(f'm_haniwa_ovl/{m} TROP LONG'); continue
        put('m_haniwa_ovl/' + m, d)

    # 4. avertissements : wr_win_data[i] = {lines*, n, sx, sy}, ligne = {x, y, str*, len}
    i_sec, a, s = P.find('m_warning_ovl.o', 'wr_win_data')
    for i in range(s // 16):
        lp = P.ptr(i_sec, a + i * 16)
        n, sx, sy = struct.unpack('>Iff', P.raw(i_sec, a + i * 16 + 4, 12))
        pos(f'm_warning_ovl/win.{i}', sx, sy)
        if not lp: continue
        for j in range(n):
            x, y, _, ln = struct.unpack('>ffII', P.raw(lp[0], lp[1] + j * 16, 16))
            sp = P.ptr(lp[0], lp[1] + j * 16 + 8)
            k = f'm_warning_ovl/win.{i}.{j}'
            put(k, P.raw(sp[0], sp[1], ln)); pos(k, x, y)

    # 5. plan : mMP_label_data[11] -> label {x, y, gfx*, words*[2]} -> mot {x, y, str*, len}
    i_sec, a, s = P.find('m_map_ovl.o', 'mMP_label_data')
    for i in range(s // 4):
        lp = P.ptr(i_sec, a + i * 4)
        x, y = struct.unpack('>ff', P.raw(lp[0], lp[1], 8)); pos(f'm_map_ovl/label.{i}', x, y)
        for j in range(2):
            wp = P.ptr(lp[0], lp[1] + 12 + j * 4)
            k = f'm_map_ovl/label.{i}.{j}'
            if not wp: put(k, b'', '(mot absent en FR)'); continue
            wx, wy, _, ln = struct.unpack('>ffII', P.raw(wp[0], wp[1], 16))
            sp = P.ptr(wp[0], wp[1] + 8)
            put(k, P.raw(sp[0], sp[1], ln) if sp else b''); pos(k, wx, wy)

    # 6. titres de saisie : mLE_win_data[7], titre a +12 (x, y), +24 str*, +28 len
    i_sec, a, s = P.find('m_ledit_ovl.o', 'mLE_win_data')
    sz = s // 7
    for i in range(7):
        b = a + i * sz
        x, y = struct.unpack('>ff', P.raw(i_sec, b + 12, 8))
        ln, = struct.unpack('>I', P.raw(i_sec, b + 28, 4))
        sp = P.ptr(i_sec, b + 24)
        k = f'm_ledit_ovl/title.{i}'
        put(k, P.raw(sp[0], sp[1], ln)); pos(k, x, y)

    # 7. carnet d'adresses : title_table / title_length / offset (statiques locales)
    tt = P.find('m_address_ovl.o', 'title_table'); tl = P.data('m_address_ovl.o', 'title_length')
    of = P.data('m_address_ovl.o', 'offset')
    for i in range(2):
        sp = P.ptr(tt[0], tt[1] + i * 4); ln, = struct.unpack('>I', tl[i * 4:i * 4 + 4])
        k = f'm_address_ovl/title.{i}'
        put(k, P.raw(sp[0], sp[1], ln))
        if of: pos(k, *struct.unpack('>ff', of[i * 8:i * 8 + 8]))

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'textes.bin'), 'wb') as fp:
        for k, v in recs.items():
            kb = k.encode('ascii'); fp.write(struct.pack('<H', len(kb)) + kb + struct.pack('<H', len(v)) + v)
    with open(os.path.join(H, 'out_textes_vf.txt'), 'w', encoding='utf-8') as fp:
        fp.write('\n'.join(notes) + '\n')
    return len([k for k in recs if not k.endswith('@pos')]), notes


if __name__ == '__main__':
    n, notes = main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, '..', 'vf-data'))
    print('\n'.join(notes)); print(n, 'textes ecrits')
