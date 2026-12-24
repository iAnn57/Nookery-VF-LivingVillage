"""Genere le dossier vf-data (version francaise pour le port PC Nookery) a partir de l'ISO PAL.

Lecture seule des ISO. Usage :
    python -I vf-tools/build_vf_data.py [--genre m|f] [--out DOSSIER]

Contenu genere :
  aram/      banques de texte au format US (table u32 + donnees), memes noms que dans forest_1st/2nd.arc
  assets/    tableaux du rel PAL (noms d'objets, police, textures avec du texte) + manifest.txt
  font_widths.bin   largeurs des 256 glyphes (table PAL)
  articles.bin      articles FR (indefini) des objets, dans l'ordre itemArt_* US puis ftrArt
  textes.bin        textes codes en dur du port (menus, avertissements...), voir build_vf_texts.py
  VERSION.txt       informations de generation
"""
import argparse, json, os, struct, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from common import usa, pal, rarc, yaz0
from mapsym import RelSyms
from bmg2us import TagMapper, convert, bouton_avant_choix, lopin_en_case
from actext import bmg, us_table

H = os.path.dirname(os.path.abspath(__file__))

# banque -> (archive US, prefixe US, archive PAL, fichier PAL)
BANKS = [('message', 'forest_2nd.arc', 'data/message_data', 'forest_msg.arc', 'data/msg.bin')]
for _n in ['mail', 'maila', 'mailb', 'mailc', 'ps', 'psz', 'select', 'string', 'super', 'superz']:
    BANKS.append((_n, 'forest_1st.arc', f'data/{_n}_data', 'forest_1st_script.arc', f'data/{_n}.bin'))

# fichiers ARAM repris tels quels du PAL (meme format, meme taille)
RAW_ARAM = [('forest_2nd.arc', 'data/npc_name_str_table.bin'), ('forest_2nd.arc', 'data/my_original.bin')]
# textures (.bti) avec du texte, ressources ARAM elles aussi (taille PAL <= US)
RAW_ARAM_BTI = [('forest_2nd.arc', f'data/{n}.bti') for n in
                ['mura_spring', 'mura_summer', 'mura_fall', 'mura_winter', 'odekake']]

# ordre des categories itemArt_* dans m_item_name.c (US) -> nom artInfo_* PAL
ART_ORDER = [('Paper', 256), ('Money', 4), ('Tool', 92), ('Fish', 40), ('Cloth', 255), ('Etc', 49),
             ('Carpet', 67), ('Wall', 67), ('Fruit', 8), ('Plant', 11), ('MiniDisk', 55), ('Diary', 16),
             ('Ticket', 96), ('Insect', 45), ('Hukubukuro', 2), ('Kabu', 4)]
FTR_NUM = 1266


def gx_ia4_to_n64_ia8(d, w, h):
    """Texture GX IA4 (tuiles 8x4, alpha dans le quartet haut) -> IA8 N64 lineaire (intensite dans le quartet haut).
    Le PAL a converti lat_tegami_end_tex ("Fin") au format GX, l'US l'a garde au format N64 : sans conversion
    le port affiche un pave vert illisible a la fin du texte dans l'editeur."""
    out = bytearray(w * h); i = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 8):
            for y in range(4):
                for x in range(8):
                    v = d[i]; i += 1
                    out[(by + y) * w + bx + x] = ((v & 15) << 4) | (v >> 4)
    return bytes(out)


# assets dont le format differe entre PAL et US : symbole -> conversion PAL -> US
ASSET_FIX = {'lat_tegami_end_tex': lambda d: gx_ia4_to_n64_ia8(d, 32, 32)}
# textures redessinees a la main (vf-tools/textures_manuelles/<symbole>.bin, meme taille et format que le PAL)
# kan_win_acre_tex : "Lopin" -> "Case" sur le plan du village
for _fn in (os.listdir(os.path.join(H, 'textures_manuelles')) if os.path.isdir(os.path.join(H, 'textures_manuelles')) else []):
    if _fn.endswith('.bin'):
        ASSET_FIX[_fn[:-4]] = (lambda path: lambda d: (lambda n: n if len(n) == len(d) else d)(open(path, 'rb').read()))(
            os.path.join(H, 'textures_manuelles', _fn))


def build_table(msgs, slots):
    """Table US : entree k = offset de fin du message k ; slots restants a 0."""
    if len(msgs) > slots:
        raise ValueError(f'{len(msgs)} messages > {slots} emplacements')
    ends = []; pos = 0
    for m in msgs:
        pos += len(m); ends.append(pos)
    ends += [0] * (slots - len(ends))
    return struct.pack(f'>{slots}I', *ends)


def pad32(b):
    return b + b'\0' * ((-len(b)) % 32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--genre', choices=['m', 'f'], default='m',
                    help="genre du joueur pour les variantes de texte (m = masculin, par defaut)")
    ap.add_argument('--out', default=os.path.join(H, '..', 'vf-data'))
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(os.path.join(out, 'aram'), exist_ok=True)
    os.makedirs(os.path.join(out, 'assets'), exist_ok=True)

    u = usa(); f = pal('Frn')
    uarc = {k: rarc(u.get(k)) for k in ['forest_1st.arc', 'forest_2nd.arc']}
    parc = {k: rarc(f.get(k)) for k in ['forest_1st_script.arc', 'forest_msg.arc', 'forest_2nd.arc']}
    open(os.path.join(H, 'out_msg_color.bmc'), 'wb').write(parc['forest_msg.arc']['data/msg_color.bmc'])
    mapper = TagMapper()
    report = {'genre': args.genre, 'banques': {}}

    # 1. banques de texte
    for name, ua, up, pa, pp in BANKS:
        us_tab = uarc[ua][up + '_table.bin']; us_dat = uarc[ua][up + '.bin']
        n_us = len(us_table(us_tab, us_dat))
        fr = bmg(parc[pa][pp])['msgs']
        conv = [lopin_en_case(bouton_avant_choix(convert(m, mapper, args.genre))) for m in fr[:n_us]]
        # Une entree vide en US doit rester vide : le code la concatene parfois sans condition
        # (ex. string 0x1E4, suffixe JP 'mura' ajoute apres le nom de ville).
        us_msgs = us_table(us_tab, us_dat)
        vides = [i for i, x in enumerate(us_msgs) if not x and i < len(conv) and conv[i]]
        for i in vides: conv[i] = b''
        conv += [b''] * (n_us - len(conv))
        table = build_table(conv, len(us_tab) // 4)
        data = pad32(b''.join(conv))
        fn = up.split('/')[-1]
        open(os.path.join(out, 'aram', fn + '.bin'), 'wb').write(data)
        open(os.path.join(out, 'aram', fn + '_table.bin'), 'wb').write(table)
        report['banques'][name] = {'entrees': n_us, 'entrees_pal': len(fr), 'octets': len(data), 'vides_us': len(vides),
                                   'octets_us': len(us_dat)}
        print(f'{name:8s} {n_us:6d} entrees ({len(fr)} PAL)  {len(data):8d} o (US {len(us_dat)})')
    report['balises'] = {k: v for k, v in mapper.used.items()}
    report['balises_inconnues'] = {f'{g},{t}': n for (g, t), n in mapper.unknown.items()}

    for arc, path in RAW_ARAM:
        d = parc[arc][path]; assert len(d) == len(uarc[arc][path])
        open(os.path.join(out, 'aram', path.split('/')[-1]), 'wb').write(d)
    for arc, path in RAW_ARAM_BTI:
        d = parc[arc][path]; assert len(d) <= len(uarc[arc][path])
        open(os.path.join(out, 'aram', path.split('/')[-1]), 'wb').write(d)

    # 2. assets du rel (meme symbole, meme taille, contenu different)
    diff = json.load(open(os.path.join(H, 'out_asset_diff.json')))
    rels = [RelSyms(yaz0(f.get(r + '.rel.szs')), f.get(r + '.map').decode('latin-1'))
            for r in ['forestd', 'foresta', 'foresti', 'foresto']]
    manifest = []
    for sym, size in diff:
        for p in rels:
            hit = next(((p, sec) for sec in p.base if sym in p.secs.get(sec, {})), None)
            if hit:
                o, s = p.find(sym, hit[1]); assert s == size
                d = p.rel[o:o + s]; d = ASSET_FIX[sym](d) if sym in ASSET_FIX else d
                open(os.path.join(out, 'assets', sym + '.bin'), 'wb').write(d)
                manifest.append(f'{sym} {size}'); break
    open(os.path.join(out, 'assets', 'manifest.txt'), 'w').write('\n'.join(manifest) + '\n')
    report['assets'] = len(manifest)
    print('assets', len(manifest))

    # 3. largeurs de police + articles (foresta.rel PAL)
    pa_ = rels[1]
    widths = pa_.get('offset_data$396')
    assert len(widths) == 256
    open(os.path.join(out, 'font_widths.bin'), 'wb').write(widths)
    arts = bytearray()
    for cat, n in ART_ORDER:
        info = pa_.get('artInfo_' + cat); assert len(info) == 3 * n, cat
        arts += bytes(0 if info[3*k] == 0xFF else info[3*k] + 1 for k in range(n))
    info = pa_.get('ftrArt'); assert len(info) >= 3 * FTR_NUM
    arts += bytes(0 if info[3*k] == 0xFF else info[3*k] + 1 for k in range(FTR_NUM))
    open(os.path.join(out, 'articles.bin'), 'wb').write(arts)
    print('articles', len(arts))

    # 4. textes codes en dur du port (menus, avertissements, plan...) -> textes.bin
    import build_vf_texts
    n_txt, _ = build_vf_texts.main(out)
    report['textes_en_dur'] = n_txt
    print('textes en dur', n_txt, '(detail : vf-tools/out_textes_vf.txt)')

    report['date'] = time.strftime('%Y-%m-%d %H:%M')
    json.dump(report, open(os.path.join(out, 'VERSION.txt'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('vf-data ecrit dans', out)


if __name__ == '__main__':
    main()
