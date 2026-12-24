# Cerveau IA du mod Living Village (Nookery).
#
# Tourne a cote du jeu, dans le dossier living-village. Le jeu ne parle jamais au reseau :
#  - le cerveau prepare a l'avance la prochaine replique de l'habitant dans replique.txt ;
#  - quand tu parles a l'habitant, le jeu la lit (instantane) et la renomme en replique-lue.txt ;
#  - le cerveau l'ajoute alors a la memoire (memoire.json) et en prepare une nouvelle,
#    en tenant compte du contexte ecrit par le jeu (contexte.txt : joueur, heure, meteo) ;
#  - conversation libre : le jeu ecrit ce que tape le joueur dans question.txt, le cerveau
#    repond dans reponse.txt (le jeu affiche une bulle "..." en attendant).
#
# Lancement : lancer-cerveau.bat (ou : python cerveau.py). Aucune dependance a installer.
# Cle Gemini : OBLIGATOIREMENT dans cle-gemini.txt, dans ce dossier living-village
# (le jeu reste autonome quand on le copie ailleurs).

import datetime
import json
import os
import random
import re
import sys
import time
import zlib
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ICI, "config.txt")
CONTEXTE = os.path.join(ICI, "contexte.txt")
MEMOIRE = os.path.join(ICI, "memoire.json")
LIENS = os.path.join(ICI, "liens.txt")  # changements de liens entre habitants, lus par le jeu


# Plusieurs habitants IA (config : habitant = Kiki, Pierrot). Fichiers d'echange par habitant :
# replique-kiki.txt, replique-lue-kiki.txt, question-kiki.txt, reponse-kiki.txt.
EN_JEU = os.path.join(ICI, "en-jeu.txt")  # touche par le jeu toutes les ~30 s pendant une partie
HABITANTS_JEU = os.path.join(ICI, "habitants.txt")  # ecrit par le jeu : ile + habitants presents


def lire_habitants_jeu():
    """(ile, ile_id, [(nom, personnalite)]) d'apres habitants.txt, ou (None, None, [])."""
    ile, ile_id, liste = None, None, []
    if os.path.exists(HABITANTS_JEU):
        with open(HABITANTS_JEU, encoding="utf-8-sig") as f:
            for ligne in f:
                if "=" not in ligne:
                    continue
                k, v = (x.strip() for x in ligne.split("=", 1))
                if k == "ile":
                    ile = v
                elif k == "ile_id":
                    ile_id = v
                elif k == "habitant" and v:
                    nom, _, perso = v.partition("|")
                    liste.append((nom.strip(), perso.strip()))
    return ile, ile_id, liste


def mode_tous(cfg):
    return cfg.get("habitant", "").strip().lower() in ("tous", "tout", "all")


def habitants(cfg):
    if mode_tous(cfg):
        ile, _, liste = lire_habitants_jeu()
        return [nom for nom, _ in liste] if ile else []  # pas d'ile (ecran titre) : personne
    return [h.strip() for h in cfg.get("habitant", "Kiki").split(",") if h.strip()] or ["Kiki"]


def perso_jeu(nom):
    for n, perso in lire_habitants_jeu()[2]:
        if n == nom:
            return perso
    return ""


def slug(nom):
    out = "".join(c.lower() if c.isascii() and c.isalnum() else ("" if not c.isascii() else "_") for c in nom)
    return out or "habitant"


def fichier(base, nom):
    return os.path.join(ICI, f"{base}-{slug(nom)}.txt")


def migrer_anciens_fichiers(premier):
    """Avant le mode multi-habitants, les fichiers n'avaient pas de nom d'habitant."""
    for base in ("replique", "replique-lue", "question", "reponse"):
        ancien = os.path.join(ICI, base + ".txt")
        if os.path.exists(ancien):
            try:
                os.replace(ancien, fichier(base, premier))
            except OSError:
                pass


# ---------------------------------------------------------------------------------------------
# Langue (menu Mods > « Langue des habitants », ligne "langue = fr|en" d'options.txt). Les consignes a
# l'IA restent en francais (une seule version a entretenir) : en anglais, on lui demande d'ecrire en
# anglais tout ce que le joueur lira. Les mots echanges avec le jeu (etiquettes, humeurs, objets,
# caracteres) restent en francais dans tous les cas ; le jeu les traduit a l'affichage.
# T("francais", "anglais") : textes fixes ecrits par le cerveau.
# ---------------------------------------------------------------------------------------------
LANGUE_LUE = [0.0, "fr"]


def langue():
    if time.time() - LANGUE_LUE[0] > 1:
        LANGUE_LUE[1] = "en" if lire_cles_valeurs(OPTIONS).get("langue", "fr") == "en" else "fr"
        LANGUE_LUE[0] = time.time()
    return LANGUE_LUE[1]


def anglais():
    return langue() == "en"


def T(fr, en):
    return en if anglais() else fr


CONSIGNE_ANGLAIS = """

LANGUAGE - THIS RULE OVERRIDES EVERYTHING ABOVE: the player reads ENGLISH. The instructions, the character sheet and some memories are in French, but every sentence you write (lines, letters, diary, summaries, rumors, reasons, captions) must be in natural, casual, correct English, like the American version of Animal Crossing. Never leave French words in it, and translate anything you quote from a French memory.
- Keep every technical element EXACTLY as given, in French: tags such as {amitie:N}, {lien:Nom:N}, {humeur:MOT:...}, {cadeau:OBJET}, {quete:OBJET}, {rumeur:...}, {couple:oui}, {mariage:non}, {croit:oui}, {joueur}, {tic}; the words MOT and OBJET chosen from their lists; emotion labels such as [joie]; JSON keys. Only the free text inside {rumeur:...} and the reason in {humeur:MOT:...} are in English.
- Use a tag only where the instructions explicitly ask for one. Summaries, JSON values, captions, diary pages and letters are plain sentences without any tag or catchphrase list.
- Names in English: clochettes = Bells, Keke Laglisse = K.K. Slider, Porcelette = Joan, Noel = Toy Day, Resetti = Mr. Resetti, chipie = peppy, sportif = jock, grincheux = cranky.
- English punctuation: no space before ! or ?."""
RAPPEL_ANGLAIS = "\n\n(Remember: write in English. Tags, [emotion] labels and JSON keys: exactly as given, and only where asked.)"

# Fiche par defaut quand personnalite-<nom>.txt n'existe pas encore.
FICHES_TYPES = {
    "normale": "douce, polie, attentionnee, un peu reveuse",
    "chipie": "pleine d'energie, enthousiaste, un peu etourdie, adore la mode et les ragots",
    "paresseux": "tranquille, gourmand, reveur, adore manger et faire la sieste, un peu naif",
    "sportif": "energique, competitif, obsede par le sport et les muscles, toujours positif",
    "grincheux": "bougon, rale souvent, franc et sarcastique, mais a un bon fond qu'il cache",
    "snob": "elegante, un peu hautaine, soucieuse des apparences, aime les belles choses",
}

MODELES_PAR_DEFAUT = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
PEREMPTION = 2 * 60 * 60  # secondes avant de refaire une replique preparee mais pas encore dite
API = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


def log(msg):
    ligne = datetime.datetime.now().strftime("[%H:%M:%S] ") + msg
    print(ligne, flush=True)
    try:
        chemin = os.path.join(ICI, "cerveau.log")
        # Journal limite a ~1 Mo : au-dela, l'ancien devient cerveau.log.1 (le precedent est remplace).
        if os.path.exists(chemin) and os.path.getsize(chemin) > 1_000_000:
            os.replace(chemin, chemin + ".1")
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")
    except OSError:
        pass


def lire_cles_valeurs(chemin):
    out = {}
    if not os.path.exists(chemin):
        return out
    with open(chemin, encoding="utf-8-sig") as f:
        for ligne in f:
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#") or "=" not in ligne:
                continue
            k, v = ligne.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "voisin" or k.startswith("voisin_"):  # une ligne par voisin : on les garde toutes
                out.setdefault("voisins" + k[len("voisin"):], []).append(v)
            else:
                out[k] = v
    return out


def trouver_cle():
    p = os.path.join(ICI, "cle-gemini.txt")
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig") as f:
            return f.read().strip() or None
    return None


# Une memoire par ile (memoire-<ile>-<numero>.json) : une nouvelle ile repart de zero, meme si un
# habitant porte le meme nom. memoire.json (avant ce mode) va a l'ile ou vivent ses habitants.
FICHIER_MEMOIRE = MEMOIRE


def fichier_memoire_ile():
    ile, ile_id, liste = lire_habitants_jeu()
    if not ile:
        return None, None
    return os.path.join(ICI, f"memoire-{slug(ile)}-{ile_id or 0}.json"), liste


def choisir_memoire():
    """Renvoie le fichier memoire de l'ile chargee (migre memoire.json la premiere fois)."""
    chemin, liste = fichier_memoire_ile()
    if not chemin:
        return FICHIER_MEMOIRE
    if not os.path.exists(chemin) and os.path.exists(MEMOIRE):
        try:
            with open(MEMOIRE, encoding="utf-8") as f:
                ancienne = json.load(f)
            noms = {r.get("habitant", "Kiki") for r in ancienne.get("repliques", [])}
            presents = {nom for nom, _ in liste}
            if noms and noms <= presents:  # tous ses habitants vivent ici : c'est cette ile
                os.replace(MEMOIRE, chemin)
                log(f"Memoire existante rangee pour l'ile : {os.path.basename(chemin)}")
        except (OSError, ValueError):
            pass
    return chemin


def charger_memoire(chemin=None):
    global FICHIER_MEMOIRE
    FICHIER_MEMOIRE = chemin or FICHIER_MEMOIRE
    if os.path.exists(FICHIER_MEMOIRE):
        try:
            with open(FICHIER_MEMOIRE, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            log(f"{os.path.basename(FICHIER_MEMOIRE)} illisible, on repart d'une memoire vide (copie .bak)")
            os.replace(FICHIER_MEMOIRE, FICHIER_MEMOIRE + ".bak")
    return {"repliques": []}


def sauver_memoire(mem):
    tmp = FICHIER_MEMOIRE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FICHIER_MEMOIRE)


# Le jeu n'a que les lettres latines (accents francais compris) : on nettoie le reste.
REMPLACEMENTS = {
    "\u0153": "oe", "\u0152": "Oe", "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
    "\u00ab": '"', "\u00bb": '"', "\u2026": "...", "\u2013": "-", "\u2014": "-", "\u00a0": " ",
    "\u202f": " ",
}


EMOTIONS = ["neutre", "joie", "rire", "amour", "coeur", "idee", "surprise", "choc", "triste", "pleurs",
            "colere", "boude", "gene", "inquiete", "peur", "fatigue"]


def sans_emotions(texte):
    return re.sub(r"\[[^\]]*\]\s*", "", texte)


def nettoyer(texte):
    texte = texte.strip().strip('"').strip()
    texte = re.sub(r"\]\s*", "] ", texte)  # "[joie]Coucou" -> "[joie] Coucou"
    for a, b in REMPLACEMENTS.items():
        texte = texte.replace(a, b)
    texte = re.sub(r"\s+", " ", texte)
    texte = "".join(c for c in texte if c in "{}|" or (32 <= ord(c) < 127) or (0xC0 <= ord(c) <= 0xFF))
    # au plus 3 bulles et ~330 caracteres
    bulles = [b.strip() for b in texte.split("|") if b.strip()][:3]
    texte = " | ".join(bulles)
    if len(texte) > 400:
        # On coupe a la fin d'une phrase, jamais au milieu (sinon "dans une vieille boite de...").
        debut = texte[:400]
        fin = max(debut.rfind(". "), debut.rfind("! "), debut.rfind("? "), debut.rfind(" | "))
        if debut[-1:] in ".!?":
            fin = len(debut) - 1
        texte = debut[:fin + 1].rstrip(" |") if fin > 120 else debut.rsplit(" ", 1)[0] + "..."
    return texte


FIN_MARQUEUR = "--- fin de la conversation (au revoir) ---"
MOTS_AU_REVOIR = re.compile(
    r"\b(au ?revoir|bye|ciao|tchao|a\+|à\+|a plus|à plus|a bientot|à bientôt|a bientôt|à bientot|a demain|à demain|"
    r"bonne (journee|journée|soiree|soirée|nuit)|je (te laisse|dois (y aller|partir|filer|te laisser)|vais (y aller|partir|"
    r"filer|te laisser)|file|y vais))\b", re.IGNORECASE)


AU_REVOIR_ANGLAIS = re.compile(
    r"\b(good ?-?bye|bye|farewell|take care|so long|good ?night|(see|catch|talk to) (you|ya)( all)? "
    r"(later|soon|tomorrow|around|next time)|have a (good|nice|great|lovely) (day|evening|night|afternoon|one)|"
    r"(have to|got to|gotta|must|should) (go|leave|run|get going)(?= now|[ ]*([.!,]|$)))|^\s*(see (you|ya)|later)[ .!]*$",
    re.IGNORECASE)


def dit_au_revoir(texte):
    return bool(MOTS_AU_REVOIR.search(texte or "") or (anglais() and AU_REVOIR_ANGLAIS.search(texte or "")))


def cloturer(mem, habitant, joueur):
    """Le joueur a dit au revoir : le sujet est clos, la prochaine conversation en ouvrira un autre."""
    rep_ = mem["repliques"]
    siens = [r for r in rep_ if r.get("habitant", "Kiki") == habitant]
    if siens and siens[-1].get("qui") == "fin":
        return
    rep_.append({"date": datetime.datetime.now().isoformat(timespec="minutes"), "habitant": habitant,
                 "qui": "fin", "joueur": joueur, "texte": ""})
    sauver_memoire(mem)
    replique_f = fichier("replique", habitant)
    if os.path.exists(replique_f):  # l'ouverture preparee continuait peut-etre le meme sujet
        os.remove(replique_f)
    log(f"Conversation avec {habitant} close (au revoir) : nouveau sujet la prochaine fois")


def historique(mem, habitant, joueur, n=20, premier="Kiki", seulement_ce_joueur=True):
    """Derniers echanges de l'habitant. Chaque joueur de l'ile a sa propre histoire avec lui :
    par defaut, seulement les echanges avec le joueur actuel (les autres servent de ragots)."""
    lignes = []
    siens = [r for r in mem["repliques"] if r.get("habitant", premier) == habitant
             and (not seulement_ce_joueur or not joueur or not r.get("joueur") or r.get("joueur") == joueur)]
    for r in siens[-n:]:
        if r.get("qui") == "fin":
            lignes.append(FIN_MARQUEUR)
            continue
        nom_joueur = r.get("joueur") or joueur or "le joueur"
        qui = nom_joueur if r.get("qui") == "joueur" else habitant
        texte = sans_emotions(r["texte"]).replace("{joueur}", nom_joueur).replace("{tic}", "")
        lignes.append(f"{qui} : {texte}")
    return lignes


def construire_prompt(cfg, ctx, mem, question=None, habitant=None):
    tous = habitants(cfg)
    habitant = habitant or tous[0]
    s_ = slug(habitant)
    fiche_path = os.path.join(ICI, "personnalite-" + s_ + ".txt")
    fiche = ""
    if os.path.exists(fiche_path):
        with open(fiche_path, encoding="utf-8-sig") as f:
            fiche = f.read().strip()
    else:
        perso = ctx.get("perso_" + s_, "") or perso_jeu(habitant)
        if perso:
            fiche = (f"{habitant} a le caractere \"{perso}\" d'Animal Crossing : {FICHES_TYPES.get(perso, '')}. "
                     "Invente-lui des gouts, des souvenirs et des opinions coherents avec ce caractere.")
    maintenant = datetime.datetime.now()
    joueur = ctx.get("joueur", "")
    deja = historique(mem, habitant, joueur, premier="Kiki")
    # Infos vues par CET habitant (le jeu les ecrit pour chaque habitant IA).
    amitie = ctx.get("amitie_joueur_" + s_) or (ctx.get("amitie_joueur") if ctx.get("habitant") == habitant else "")
    voisins = ctx.get("voisins_" + s_) or (ctx.get("voisins") if ctx.get("habitant") == habitant else [])
    # Ce que les autres habitants IA ont raconte recemment au joueur (pour en parler entre voisins).
    ragots = []
    for autre in tous:
        if autre != habitant:
            for ligne in historique(mem, autre, joueur, n=2 if len(tous) > 3 else 4, premier="Kiki",
                                    seulement_ce_joueur=False):
                if ligne != FIN_MARQUEUR:
                    ragots.append(ligne)
    ragots = ragots[-8:]
    # Ce qui s'est passe recemment entre cet habitant et ses voisins (rencontres hors de la vue du joueur).
    vecu = [r for r in mem.get("rencontres", []) if habitant in (r.get("a"), r.get("b"))][-4:]
    exemple = T("\"[joie] Coucou, {joueur} ! | [inquiete] Tu as l'air fatigue, {tic}...\"",
                "\"[joie] Hey there, {joueur}! | [inquiete] You look tired, {tic}...\"")
    systeme = f"""Tu es {habitant}, un habitant du village dans le jeu video Animal Crossing (GameCube).
Tu parles au joueur dans une bulle de dialogue du jeu.

Ta personnalite :
{fiche or "Une habitante gentille et un peu reveuse."}

Comment tu converses (le plus important) :
- Tu as du repondant : tu reponds VRAIMENT a ce qu'on te dit, avec du concret (un souvenir, un detail, une anecdote du village, un avis tranche).
- Ne reformule jamais la question du joueur ("tu veux savoir si...") : reponds directement.
- Tu as ta propre vie, tes gouts, tes opinions et tes petits secrets : invente des details coherents avec ta fiche et garde-les ensuite.
- Tu peux taquiner, plaisanter, etre surprise, pas d'accord, curieuse. Evite les banalites et les reponses vagues.
- Relance souvent : une question sur lui, une proposition, ou une info qui donne envie de continuer.
- Ne repete pas les memes formules ni les memes sujets que dans vos derniers echanges.

Ce que tu ne peux pas faire (le jeu ne le permet pas encore) :
- Tu ne peux pas te deplacer pour le joueur, donner rendez-vous, l'emmener quelque part, jouer avec lui (bonhomme de neige, boules de neige...) ni lui donner un objet.
- Ne propose donc jamais de rendez-vous ni d'activite a faire ensemble "tout de suite" ; parle plutot de ce que tu as fait, de ce que tu aimerais faire un jour, ou pose-lui des questions.
- N'invente pas ce que le joueur a fait ou porte : tu ne le vois pas, demande-lui.

Regles d'ecriture (tres important) :
- {T("Francais naturel et familier, tutoiement, comme dans la VF du jeu.", "Anglais naturel et familier, comme dans la version americaine du jeu.")}
- Orthographe et grammaire impeccables : relis chaque mot (accords, conjugaisons, pas de faute de frappe).
- En general 2 ou 3 bulles (1 seule si c est juste "oui" ou "salut"), de 1 ou 2 phrases courtes chacune (90 caracteres maximum par bulle), separees par " | ".
- Ecris {{joueur}} a la place du nom du joueur, et pas a chaque fois. Ton tic de langage : ecris {T('", {tic} !"', '", {tic}!"')} ou ", {{tic}}." a la fin d'une phrase, seulement une reponse sur trois environ.
- Commence chaque bulle par une etiquette d'emotion qui donne l'expression de ton visage, parmi :
  {" ".join("[" + e + "]" for e in EMOTIONS)}
  Exemple : {exemple}
  Choisis l'emotion qui correspond vraiment a ce que tu dis et ressens.
- Pas d'emoji, pas de guillemets, pas de markdown, pas de didascalies. Uniquement ce que tu dis.
- Le joueur peut te repondre : tu peux lui poser une question de temps en temps.
- Souviens-toi de ce qu'il t'a dit et ne repete pas ce que tu as deja dit.
- Reste dans le monde du jeu (le village, les habitants, la peche, les insectes, les fruits...)."""
    contexte = contexte_monde(ctx, habitant, joueur)
    if joueur:
        contexte.append(f"Le joueur s'appelle {joueur} (ecris {{joueur}} dans ta replique).")
    if amitie:
        contexte.append(f"Ton amitie avec le joueur : {amitie} (de -100 a +100).")
        contexte.append(ton_selon_amitie(amitie_de(ctx, habitant)))
    contexte.extend(contexte_amour(mem, ctx, habitant, joueur, question))
    contexte.extend(contexte_quete(mem, ctx, habitant, joueur, question))
    contexte.extend(contexte_reconciliation(mem, ctx, habitant, joueur, question))
    contexte.extend(contexte_visite(mem, ctx, habitant, joueur, question))
    hum = humeur_de(mem, habitant) if option("humeur") else None
    if hum:
        contexte.append(f"Ton humeur du moment : {hum['humeur']} ({hum['raison']}). Laisse-la colorer ton ton et tes "
                        "etiquettes d'emotion, sans forcement la dire ; si on te demande comment tu vas, reponds selon elle.")
    if option("rumeurs"):
        entendues = rumeurs_de(mem, habitant)
        if entendues:
            contexte.append("Rumeurs que tu as entendues au village (tu peux les colporter a ta facon, en precisant "
                            "de qui tu les tiens, avec gourmandise ou prudence selon ton caractere ; ne les invente "
                            "pas plus grosses qu'elles ne sont) :\n" + "\n".join(
                                f"- {v['version']} (entendu de {v.get('de', '?')}"
                                + ("" if v.get("croit", True) else ", tu n'y crois pas trop") + ")"
                                for _, v in entendues))
    if voisins:
        contexte.append("Tes voisins au village et ce que tu penses d'eux (tu peux en parler) :\n- "
                        + "\n- ".join(voisins))
    if vecu:
        contexte.append("Ce qui s'est passe recemment entre toi et tes voisins (tu peux le raconter au joueur, "
                        "avec ton point de vue et ton caractere) :\n" + "\n".join(
                            f"- {r['resume']}" for r in vecu))
    if ragots:
        contexte.append("Tu as entendu ces bribes de conversation recentes entre le joueur et tes voisins "
                        "(tu peux y faire allusion, comme des ragots de village) :\n" + "\n".join(ragots))
    faits = actions_recentes(mem, joueur) if option("actions") else []
    if faits:
        contexte.append(f"Ce que {joueur or 'le joueur'} a fait recemment au village (tu l'as vu, ou un voisin te l'a "
                        "raconte ; tu peux y faire allusion naturellement, le feliciter, le taquiner ou poser une "
                        "question, sans tout reciter ; s'il t'a offert quelque chose, remercie-le) :\n" + "\n".join(faits))
    if deja:
        contexte.append("Vos derniers echanges (du plus ancien au plus recent) :\n" + "\n".join(deja))
    if question is not None and dit_au_revoir(question):
        contexte.append(f"{joueur or 'Le joueur'} vient de te dire : {question}")
        contexte.append("Il te dit au revoir : reponds par un au revoir court et chaleureux (1 ou 2 bulles), "
                        "a ta facon, SANS poser de question ni relancer la conversation.")
        contexte.append("Tout au debut de ta reponse, ecris {amitie:N} (effet sur ton amitie, -3 a 3, en general 0 ou +1).")
    elif question is not None:
        contexte.append(f"{joueur or 'Le joueur'} vient de te dire : {question}")
        contexte.append("Reponds-lui maintenant, naturellement, en restant toi-meme. Fais vivre la conversation : "
                        "termine presque toujours par une question ouverte, une proposition de sujet ou une "
                        "petite relance qui lui donne envie de te repondre (pas de phrase qui clot l'echange).")
        contexte.append("Tout au debut de ta reponse, ecris {amitie:N} : l'effet de ce qu'il vient de dire sur ton "
                        "amitie pour lui, N de -3 a 3. Bareme : 0 = banal, neutre ou simple question ; +1 = poli ou sympa "
                        "(merci, bonjour, interet pour toi) ; +2 = compliment ou attention envers toi (il te complimente, "
                        "te dit que tu es gentille, s'inquiete pour toi, te fait plaisir) ; +3 = declaration tres "
                        "touchante ; -1 = un peu vexant ou sec ; -2 = mechant ou grossier ; -3 = tres blessant.")
        contexte.append("Si ce qu'il vient de dire change ton opinion sur un voisin (il te rapporte ce que ce voisin a "
                        "dit de toi, le defend, le critique, te donne une nouvelle sur lui...), ajoute aussi "
                        "{lien:NomDuVoisin:N} juste apres {amitie:N}, N de -3 a 3 (ton lien avec ce voisin). "
                        "Sinon n'ecris rien de plus. N'invente pas de voisin qui n'est pas dans ta liste.")
        if option("rumeurs"):
            contexte.append("S'il te confie un potin ou une rumeur sur quelqu'un du village (pas sur lui-meme), "
                            "ajoute aussi {rumeur:le potin en une phrase, a la 3e personne} au debut.")
        contexte.append("Si ce qu'il vient de dire change nettement ton humeur, ajoute aussi {humeur:MOT:raison courte} "
                        "au debut, MOT parmi : " + ", ".join(HUMEURS) + ". Sinon n'ecris rien.")
        contexte.append("Si dans ta reponse tu promets (ou acceptes) d'offrir quelque chose au joueur, ajoute aussi "
                        "{cadeau:OBJET} au debut, OBJET parmi : " + ", ".join(OBJETS_CADEAU) + " (choisis le plus "
                        "proche : gateau, cookies, tarte -> bonbon ; chaise, lampe -> meuble ; tee-shirt -> vetement). "
                        "Tu le lui enverras par la poste : dis-le plutot que de le donner tout de suite. "
                        "Ne promets un cadeau que si c'est naturel dans la conversation, pas a chaque fois.")
    else:
        contexte.append("C'est toi qui viens le voir pour lancer une VRAIE conversation (pas une simple remarque "
                        "sur la meteo). Choisis un sujet precis qui te tient a coeur : rebondir sur quelque chose "
                        "qu'il t'a dit avant (son plat prefere, son humeur...), lui raconter une petite histoire "
                        "qui t'est arrivee, lui demander un avis ou un conseil, lui parler d'un voisin, d'un projet "
                        "ou d'un souci. Termine TOUJOURS par une question ouverte qui lui donne envie de te "
                        "repondre. Ne recommence pas par la meteo ni par un sujet deja aborde.")
        contexte.append("Exception : si c'est ton anniversaire, celui du joueur ou un jour de fete au village et que "
                        "vous n'en avez pas encore parle dans vos derniers echanges, commence par ca.")
        if deja and deja[-1] == FIN_MARQUEUR:
            contexte.append("Votre derniere conversation s'est terminee par un au revoir : ce sujet est CLOS. "
                            "Ne le reprends pas et n'y fais pas allusion ; choisis un sujet completement different.")
    return systeme, "\n".join(contexte)


# Modeles qui ont refuse le reglage "reflexion minimale" (on ne le leur renvoie plus).
SANS_REFLEXION_MINI = set()


def reglage_reflexion(modele):
    if modele in SANS_REFLEXION_MINI:
        return None
    if modele.startswith("gemini-2.5"):
        return {"thinkingBudget": 0}
    return {"thinkingLevel": "minimal"}


def appeler_gemini(cle, modele, systeme, message, delai=6):
    config = {"temperature": 0.75, "maxOutputTokens": 400}
    if anglais() and CONSIGNE_ANGLAIS not in systeme:
        systeme = systeme.replace("en francais", "en anglais") + CONSIGNE_ANGLAIS
        message += RAPPEL_ANGLAIS
    reflexion = reglage_reflexion(modele)
    if reflexion:
        config["thinkingConfig"] = reflexion
    corps = {
        "systemInstruction": {"parts": [{"text": systeme}]},
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "generationConfig": config,
    }
    req = urllib.request.Request(
        API.format(modele),
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": cle},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            rep = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 400 and reflexion:
            # Ce modele n'accepte pas le reglage de reflexion : on reessaie sans.
            log(f"{modele} refuse la reflexion minimale, nouvel essai sans.")
            SANS_REFLEXION_MINI.add(modele)
            return appeler_gemini(cle, modele, systeme, message, delai)
        raise
    parts = rep["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


AMITIE = re.compile(r"\{\s*amiti[eé]\s*:\s*([+-]?\d+)\s*\}", re.IGNORECASE)


# ---------------------------------------------------------------------------------------------
# Humeur qui dure : chaque habitant a une humeur du jour (tiree selon son caractere), qui change
# avec ce que dit le joueur, ses cadeaux et les rencontres entre voisins, puis revient a l'humeur
# du jour au bout de quelques heures. Elle colore ses repliques et ses expressions.
HUMEURS = ["ravi", "joyeux", "content", "neutre", "pensif", "fatigué", "triste", "agacé", "vexé", "en colère"]
HUMEUR_TAG = re.compile(r"\{\s*humeur\s*:\s*([^}:]*)(?::([^}]*))?\}", re.IGNORECASE)
HUMEURS_DU_JOUR = {
    "normale": {"content": 4, "joyeux": 3, "neutre": 2, "pensif": 1, "fatigué": 1},
    "chipie": {"joyeux": 4, "ravi": 2, "content": 2, "agacé": 1},
    "paresseux": {"content": 3, "fatigué": 3, "joyeux": 2, "neutre": 1},
    "sportif": {"joyeux": 3, "content": 2, "agacé": 1, "fatigué": 1, "neutre": 1},
    "grincheux": {"agacé": 3, "neutre": 3, "pensif": 2, "content": 1},
    "snob": {"content": 3, "neutre": 2, "agacé": 2, "pensif": 1},
}
RETOUR_HUMEUR = 3 * 3600  # secondes avant de revenir a l'humeur du jour


def normaliser_humeur(mot):
    m = (mot or "").strip().lower()
    simple = m.replace("é", "e").replace("è", "e").replace("â", "a").replace("ê", "e")
    for h in HUMEURS:
        hs = h.replace("é", "e").replace("è", "e")
        if simple == hs or simple.startswith(hs) or hs.startswith(simple) and len(simple) >= 4:
            return h
    for mot_cle, h in (("colere", "en colère"), ("fach", "en colère"), ("heureu", "joyeux"), ("enthousias", "ravi"),
                       ("triste", "triste"), ("las", "fatigué"), ("ennu", "agacé"), ("vex", "vexé"), ("blesse", "vexé"), ("joye", "joyeux"), ("agac", "agacé"),
                       ("fatig", "fatigué"), ("pensi", "pensif"), ("conten", "content"), ("ravi", "ravi"),
                       # mots anglais (si l'IA traduit le mot malgre la consigne)
                       ("angry", "en colère"), ("mad", "en colère"), ("delight", "ravi"), ("thrill", "ravi"), ("cheer", "joyeux"),
                       ("happy", "content"), ("sad", "triste"), ("tired", "fatigué"), ("annoy", "agacé"), ("hurt", "vexé"),
                       ("upset", "vexé"), ("thought", "pensif")):
        if mot_cle in simple:
            return h
    return None


def humeur_de(mem, habitant):
    """Humeur actuelle {humeur, raison, base, depuis} (tiree au sort chaque jour, selon le caractere)."""
    jour = datetime.date.today().isoformat()
    h = mem.setdefault("humeurs", {}).get(habitant)
    if not h or h.get("jour") != jour:
        poids = HUMEURS_DU_JOUR.get(perso_jeu(habitant), HUMEURS_DU_JOUR["normale"])
        rnd = random.Random(f"{jour}-{habitant}")
        base = rnd.choices(list(poids), weights=list(poids.values()))[0]
        h = {"jour": jour, "base": base, "humeur": base, "raison": T("humeur du jour", "mood of the day"), "depuis": time.time()}
        mem["humeurs"][habitant] = h
        sauver_memoire(mem)
    elif h["humeur"] != h["base"] and time.time() - h.get("depuis", 0) > RETOUR_HUMEUR:
        h.update({"humeur": h["base"], "raison": T("humeur du jour", "mood of the day"), "depuis": time.time()})
        sauver_memoire(mem)
    return h


POSITIVES = {"ravi", "joyeux", "content"}
NEGATIVES = {"triste", "agacé", "vexé", "en colère"}


def changer_humeur(mem, habitant, humeur, raison, faible=False):
    """faible = evenement de fond (rencontre) : il ne balaie pas une humeur forte causee par le joueur."""
    if not option("humeur"):
        return
    humeur = normaliser_humeur(humeur)
    if not humeur:
        return
    h = humeur_de(mem, habitant)
    if h["humeur"] == humeur:
        h["depuis"] = time.time()
        return
    fort = h.get("fort") and time.time() - h.get("depuis", 0) < RETOUR_HUMEUR
    if faible and fort:
        if humeur in POSITIVES and h["humeur"] in NEGATIVES:
            # Un bon moment console un peu, sans effacer le chagrin.
            h.update({"humeur": "pensif", "raison": (h["raison"] + T(", un peu consolé par ", ", a little comforted by ") + raison)[:120],
                      "depuis": time.time()})
            sauver_memoire(mem)
            log(f"Humeur de {habitant} : pensif (un peu consolé : {raison})")
        return
    h.update({"humeur": humeur, "raison": raison[:120], "depuis": time.time(), "fort": not faible})
    sauver_memoire(mem)
    log(f"Humeur de {habitant} : {humeur} ({raison})")
    replique_f = fichier("replique", habitant)
    if os.path.exists(replique_f):  # l'ouverture preparee ne connait pas cette humeur
        os.remove(replique_f)


def extraire_humeur(texte):
    m = HUMEUR_TAG.search(texte)
    if not m:
        return texte, None, ""
    texte = HUMEUR_TAG.sub("", texte).strip()
    texte = re.sub(r"^\|\s*", "", texte).strip()
    return texte, m.group(1), (m.group(2) or "").strip()


def extraire_amitie(texte, maxi=3):
    """Retire l'etiquette {amitie:N} de la reponse ; renvoie (texte, N borne a -3..maxi)."""
    m = AMITIE.search(texte)
    if not m:
        return texte, 0
    n = max(-3, min(maxi, int(m.group(1))))
    texte = (texte[:m.start()] + texte[m.end():]).strip()
    texte = re.sub(r"^\|\s*", "", texte).strip()
    return texte, n


LIEN = re.compile(r"\{\s*lien\s*:\s*([^:{}]+?)\s*:\s*([+-]?\d+)\s*\}", re.IGNORECASE)


def extraire_liens(texte):
    """Retire les etiquettes {lien:Nom:N} ; renvoie (texte, [(nom, N borne a -3..3)])."""
    liens = [(m.group(1).strip(), max(-3, min(3, int(m.group(2))))) for m in LIEN.finditer(texte)]
    texte = LIEN.sub("", texte).strip()
    texte = re.sub(r"^\|\s*", "", texte).strip()
    return texte, liens


# ---------------------------------------------------------------------------------------------
# Promesses tenues : un habitant qui promet un cadeau l'envoie par la poste quelques minutes plus
# tard, avec une lettre ecrite par l'IA (le jeu depose lettre + objet dans la boite aux lettres).
OBJETS_CADEAU = ["pomme", "cerise", "poire", "peche", "orange", "noix de coco", "champignon", "bonbon",
                 "meuble", "vetement", "tapis", "papier peint"]
CADEAU = re.compile(r"\{cadeau:\s*([^}]*)\}", re.IGNORECASE)


def normaliser_objet(nom):
    n = (nom or "").strip().lower()
    for a, b in (("é", "e"), ("è", "e"), ("ê", "e"), ("â", "a"), ("ç", "c")):
        n = n.replace(a, b)
    if n in OBJETS_CADEAU:
        return n
    for o in OBJETS_CADEAU:
        if o in n:
            return o
    for mot, o in (("coconut", "noix de coco"), ("apple", "pomme"), ("cherr", "cerise"), ("pear", "poire"),
                   ("peach", "peche"), ("mushroom", "champignon"), ("furniture", "meuble"), ("cloth", "vetement"),
                   ("shirt", "vetement"), ("carpet", "tapis"), ("rug", "tapis"), ("wallpaper", "papier peint")):
        if mot in n:  # l'IA a traduit le mot malgre la consigne
            return o
    return "bonbon"


def extraire_cadeau(texte):
    """Retire {cadeau:objet} ; renvoie (texte, objet ou None)."""
    m = CADEAU.search(texte)
    if not m:
        return texte, None
    texte = CADEAU.sub("", texte).strip()
    texte = re.sub(r"^\|\s*", "", texte).strip()
    return texte, normaliser_objet(m.group(1))


def promettre_cadeau(mem, cfg, habitant, joueur, objet, promesse, question):
    attente = mem.setdefault("cadeaux_en_attente", [])
    if any(c["habitant"] == habitant and c["joueur"] == joueur for c in attente):
        return  # un cadeau deja en route
    minutes = float(cfg.get("cadeau", "3") or 3)
    attente.append({"habitant": habitant, "joueur": joueur, "objet": objet, "quand": time.time() + minutes * 60,
                    "promesse": promesse, "question": question})
    sauver_memoire(mem)
    log(f"{habitant} a promis un cadeau ({objet}) a {joueur} : envoi par la poste dans {minutes:g} min")


def sans_appel_anglais(lettre):
    """En anglais, le jeu ecrit "Dear <joueur>," : on retire une formule d'appel ecrite par l'IA."""
    if not anglais():
        return lettre
    return re.sub(r"^((my )?dear(est)?|hi|hey|hello|hiya|howdy)\b[^|.!?,]{0,30}[,!]\s*\|?\s*", "", lettre,
                  flags=re.IGNORECASE).strip(" |")


def lettre_spontanee(cle, modeles, mem, cfg):
    """De temps en temps, un habitant qui connait le joueur lui ecrit une lettre (sans objet) :
    au plus une par habitant et par jour, "lettres" par jour en tout (config, defaut 2, 0 = jamais),
    espacees de "lettre_minutes" (defaut 40). True si un appel a ete fait."""
    par_jour = int(float(cfg.get("lettres", "2") or 0))
    if par_jour <= 0:
        return False
    jour = datetime.date.today().isoformat()
    suivi = mem.setdefault("lettres", {})
    if suivi.get("jour") != jour:
        suivi.clear()
        suivi.update({"jour": jour, "envoyees": [], "prochaine": time.time() + 10 * 60})
    if len(suivi["envoyees"]) >= par_jour or time.time() < suivi.get("prochaine", 0):
        return False
    ctx = lire_cles_valeurs(CONTEXTE)
    joueur = ctx.get("joueur", "")
    if not joueur:
        return False
    candidats = []
    for h in habitants(cfg):
        if h in suivi["envoyees"] or os.path.exists(fichier("cadeau", h)):
            continue
        m = re.search(r"\((-?\d+)\)", ctx.get("amitie_joueur_" + slug(h), "") or "")
        if not m:
            continue  # ne connait pas encore le joueur
        echanges = [r for r in mem["repliques"] if r.get("habitant") == h and r.get("joueur") == joueur]
        if len(echanges) < 4:
            continue
        poids = max(1, int(m.group(1)) + 20)
        st = amour_de(mem, joueur, h) if option("amour") else None
        if st and st.get("etat") in ("beguin", "couple"):
            poids *= 2
        candidats.append((h, poids))
    suivi["prochaine"] = time.time() + float(cfg.get("lettre_minutes", "40") or 40) * 60 * random.uniform(0.7, 1.3)
    sauver_memoire(mem)
    if not candidats:
        return False
    habitant = random.choices([c[0] for c in candidats], weights=[c[1] for c in candidats])[0]
    hum = humeur_de(mem, habitant)
    systeme = (f"Tu es {habitant}, un habitant d'Animal Crossing. {fiche_de(habitant, ctx)}\n"
               "Tu ecris en francais correct, avec ton caractere et ta facon de parler.")
    message = "\n".join(
        [f"Tu ecris spontanement une petite lettre a {joueur}, ton voisin. Ton humeur : {hum['humeur']} ({hum['raison']}).",
         f"Votre amitie : {ctx.get('amitie_joueur_' + slug(habitant), '')}."]
        + ({"beguin": ["Tu as le beguin pour lui en secret : lettre un peu tendre et timide, sans l'avouer."],
            "couple": ["Vous etes en couple : lettre tendre et mignonne (tout public)."]}.get(
            (amour_de(mem, joueur, habitant) or {}).get("etat"), []) if option("amour") else [])
        + (["Vos derniers echanges :"] + historique(mem, habitant, joueur, n=12))
        + (["Ce qu'il a fait recemment :"] + actions_recentes(mem, joueur, n=5))
        + ["Ecris le CORPS de la lettre : 120 caracteres maximum, 2 ou 3 phrases courtes. Parle d'un souvenir de "
           "vos conversations, d'une nouvelle de ta vie ou de ce qu'il a fait, a ta facon. Pas de formule d'appel "
           f"(le jeu ecrit deja \"{T('Coucou', 'Dear')} {joueur},\"), pas de signature, pas d'emoji, pas d'etiquette."])
    texte, _ = appeler_avec_repli(cle, modeles, systeme, message)
    if not texte:
        return True
    lettre = " ".join(texte.replace("\n", " | ").split())
    lettre = re.sub(r"[\[{][^\]}]*[\]}]", "", lettre).strip(" |")
    lettre = re.sub(r"^(coucou|salut|bonjour|bonsoir|hello|cher|chere|ch[eè]re?|mon cher|ma chere)\b[^|.!?,]{0,30}[,!]\s*\|?\s*",
                    "", lettre, flags=re.IGNORECASE).strip(" |")
    lettre = sans_appel_anglais(lettre)
    lettre = lettre[:1].upper() + lettre[1:]
    tmp = fichier("cadeau", habitant) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(f"joueur = {joueur}\nobjet = aucun\nlettre = {lettre}\n")
    os.replace(tmp, fichier("cadeau", habitant))
    suivi["envoyees"].append(habitant)
    sauver_memoire(mem)
    log(f"Lettre spontanee de {habitant} pour {joueur} : {lettre}")
    return True


def envoyer_cadeaux(cle, modeles, mem):
    """Ecrit la lettre d'un cadeau arrive a echeance (un seul par passe). True si un appel a ete fait."""
    attente = mem.get("cadeaux_en_attente", [])
    for c in attente:
        if time.time() < c["quand"] or os.path.exists(fichier("cadeau", c["habitant"])):
            continue
        habitant, joueur = c["habitant"], c["joueur"]
        ctx = lire_cles_valeurs(CONTEXTE)
        systeme = (f"Tu es {habitant}, un habitant d'Animal Crossing. {fiche_de(habitant, ctx)}\n"
                   "Tu ecris en francais correct, avec ton caractere et ta facon de parler.")
        objet = c["objet"]
        nature = {"meuble": "un meuble", "vetement": "un vetement", "tapis": "un tapis",
                  "papier peint": "un papier peint"}.get(objet, objet)
        if c.get("quete"):
            c["anniversaire"] = False
        debut = ([f"{joueur} t'a apporte {c['quete']} que tu lui avais demande : tu lui envoies par la poste un "
                  f"cadeau de remerciement, {nature} (c'est l'objet joint a la lettre). Remercie-le."] if c.get("quete") else None) or ([f"C'est l'anniversaire de {joueur} aujourd'hui : tu lui envoies par la poste un cadeau, {nature} "
                  "(c'est l'objet joint a la lettre). Souhaite-lui un joyeux anniversaire."] if c.get("anniversaire") else [
            f"Tout a l'heure, {joueur} t'a dit : {c.get('question', '')}",
            f"Et tu lui as repondu : {sans_emotions(c.get('promesse', '')).replace('{joueur}', joueur)}",
            f"Tu lui envoies maintenant par la poste le cadeau promis : {nature} (c'est l'objet joint a la lettre)."])
        message = "\n".join(debut + [
            "Ecris le CORPS de la lettre : 120 caracteres maximum, 2 ou 3 phrases courtes separees par |, "
            "chaleureux, en rapport avec votre conversation. Pas de formule d'appel (le jeu ecrit deja "
            f"\"{T('Coucou', 'Dear')} {joueur},\"), pas de signature, pas d'emoji, pas d'etiquette entre accolades ou crochets.",
        ])
        texte, _ = appeler_avec_repli(cle, modeles, systeme, message)
        if not texte:
            return True  # on reessaiera plus tard
        lettre = " ".join(texte.replace("\n", " | ").split())
        lettre = re.sub(r"[\[{][^\]}]*[\]}]", "", lettre).strip(" |")
        # Le jeu ecrit deja "Coucou <joueur>," en tete : on retire une formule d'appel ecrite par l'IA.
        lettre = re.sub(r"^(coucou|salut|bonjour|bonsoir|hello|cher|chere|ch[eè]re?|mon cher|ma chere)\b[^|.!?,]{0,30}[,!]\s*\|?\s*",
                        "", lettre, flags=re.IGNORECASE).strip(" |")
        lettre = sans_appel_anglais(lettre)
        lettre = lettre[:1].upper() + lettre[1:]
        if len(lettre) > 180:
            lettre = lettre[:180].rsplit(" ", 1)[0] + "..."
        tmp = fichier("cadeau", habitant) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"joueur = {joueur}\nobjet = {objet}\nlettre = {lettre}\n")
        os.replace(tmp, fichier("cadeau", habitant))
        attente.remove(c)
        sauver_memoire(mem)
        log(f"Lettre de {habitant} pour {joueur} ({objet}) prete : {lettre}")
        return True
    return False


ACTIONS = os.path.join(ICI, "actions.txt")  # ecrit par le jeu : "joueur|HH:MM|ce qu'il a fait"


def action_anglaise(texte):
    """Action qui devient une rumeur, telle que le jeu l'ecrit (en francais), traduite pour le Livre."""
    t = texte.replace(" et ", " and ")
    for motif, en in ((r"^a vendu (.*) pour (\d+) clochettes$", r"sold \1 for \2 Bells"),
                      (r"^a offert (.*) à (.*)$", r"gave \1 to \2"),
                      (r"^a fait don au musée de : (.*)$", r"donated \1 to the museum"),
                      (r"^a fini de rembourser.*$", "finished paying off the loan to Tom Nook!")):
        if re.match(motif, t):
            return re.sub(motif, en, t)
    return texte


def lire_actions(mem):
    """Ce que le joueur a fait en jeu (peche, achats, cadeaux aux habitants...) : garde en memoire."""
    if not os.path.exists(ACTIONS):
        return
    pris = ACTIONS + ".en-cours"
    try:
        os.replace(ACTIONS, pris)
    except OSError:
        return
    with open(pris, encoding="utf-8-sig", errors="replace") as f:
        lignes = [l.strip() for l in f if l.strip()]
    os.remove(pris)
    actions = mem.setdefault("actions", [])
    jour = datetime.date.today().isoformat()
    for l in lignes:
        parts = l.split("|", 2)
        if len(parts) != 3:
            continue
        joueur, heure, texte = parts
        actions.append({"date": jour, "heure": heure, "joueur": joueur, "texte": texte})
        # Action qui fait jaser (grosse vente, cadeau, pret rembourse...) : un voisin l'a vue.
        if option("rumeurs") and random.random() < 0.35 and re.match(r"a (vendu|offert|fini de rembourser|fait don)", texte):
            temoins = habitants(lire_cles_valeurs(CONFIG))
            if temoins:
                temoin = random.choice(temoins)
                if not re.search(r"\b" + re.escape(temoin) + r"\b", texte):
                    nouvelle_rumeur(mem, T(f"{joueur} {texte}", f"{joueur} {action_anglaise(texte)}"), temoin, T("ses propres yeux", "their own eyes"), "action")
        # Un habitant concerne (cadeau offert, recu) : sa prochaine ouverture en tiendra compte.
        for h in habitants(lire_cles_valeurs(CONFIG)):
            if texte.startswith("a offert ") and re.search(r"\b" + re.escape(h) + r"$", texte):
                changer_humeur(mem, h, "ravi", T(f"{joueur} lui a offert un cadeau", f"{joueur} gave them a gift"))
            if re.search(r"\b" + re.escape(h) + r"\b", texte) and os.path.exists(fichier("replique", h)):
                os.remove(fichier("replique", h))
    del actions[:-80]
    sauver_memoire(mem)
    log(f"{len(lignes)} action(s) du joueur retenue(s) : " + " ; ".join(l.split("|", 2)[-1] for l in lignes[-3:]))


def actions_recentes(mem, joueur, n=10):
    aujourd_hui = datetime.date.today().isoformat()
    out = []
    for a in mem.get("actions", []):
        if joueur and a.get("joueur") != joueur:
            continue
        quand = a.get("heure", "") if a.get("date") == aujourd_hui else "un autre jour"
        out.append(f"- ({quand}) {a.get('joueur') or 'le joueur'} {a.get('texte', '')}")
    return out[-n:]


def cadeaux_livres(mem):
    """Le jeu a depose la lettre : l'habitant s'en souviendra."""
    for nom in os.listdir(ICI):
        if not (nom.startswith("cadeau-livre-") and nom.endswith(".txt")):
            continue
        chemin = os.path.join(ICI, nom)
        donnees = lire_cles_valeurs(chemin)
        os.remove(chemin)
        hab = next((h for h in habitants(lire_cles_valeurs(CONFIG)) if "cadeau-livre-" + slug(h) + ".txt" == nom), None)
        if not hab:
            continue
        joueur = donnees.get("joueur", "")
        mem["repliques"].append({"date": datetime.datetime.now().isoformat(timespec="minutes"), "habitant": hab,
                                 "qui": "habitant", "joueur": joueur,
                                 "texte": (T(f"(J'ai envoye une lettre a {{joueur}} : {donnees.get('lettre', '')})",
                                             f"(I sent {{joueur}} a letter: {donnees.get('lettre', '')})")
                                           if donnees.get("objet") == "aucun" else
                                           T(f"(J'ai envoye a {{joueur}} par la poste le cadeau promis ({donnees.get('objet', '')}) "
                                           f"avec une lettre : {donnees.get('lettre', '')})",
                                             f"(I mailed {{joueur}} the gift I promised, with a letter: {donnees.get('lettre', '')})"))})
        sauver_memoire(mem)
        log(f"Cadeau de {hab} recu par {joueur} (boite aux lettres)")


def ecrire_lien(a, b, points, deux_sens):
    """Une ligne par changement, ajoutee a liens.txt ; le jeu la lit et modifie le vrai lien de la sauvegarde."""
    if points == 0 or not a or not b or a == b:
        return
    with open(LIENS, "a", encoding="utf-8") as f:
        f.write(f"{a}|{b}|{points}|{1 if deux_sens else 0}\n")


def appeler_avec_repli(cle, modeles, systeme, message):
    if not attendre_fond():  # une question du joueur passe avant
        return None, None
    for modele in modeles:
        try:
            texte = appeler_gemini(cle, modele, systeme, message, delai=8)
            if texte and texte.strip():
                if anglais():  # hors dialogue, le jeu ne remplace pas {joueur} et n'attend pas d'etiquette d'humeur
                    texte = texte.replace("{joueur}", lire_cles_valeurs(CONTEXTE).get("joueur", "") or "the player")
                    texte = re.sub(r"\{humeur:[^:}]*:([^}]*)\}", r"\1", texte)
                return texte.strip(), modele
        except Exception as e:  # reseau, surcharge...
            log(f"{modele} n'a pas repondu pour une rencontre : {e}")
    return None, None


def voisins_de(ctx, habitant):
    """Lignes "Nom (perso) : relation" que le jeu a ecrites pour cet habitant."""
    return ctx.get("voisins_" + slug(habitant)) or []


def fiche_de(habitant, ctx):
    p = os.path.join(ICI, "personnalite-" + slug(habitant) + ".txt")
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig") as f:
            return f.read().strip()
    perso = ctx.get("perso_" + slug(habitant), "") or perso_jeu(habitant)
    return f"caractere {perso} : {FICHES_TYPES.get(perso, '')}" if perso else ""


def rencontre(cle, modeles, cfg, mem):
    """Hors de la vue du joueur, deux voisins se croisent : petite scene de village qui fait evoluer
    leur lien. Les habitants IA pourront ensuite la raconter au joueur."""
    ctx = lire_cles_valeurs(CONTEXTE)
    tous = habitants(cfg)
    a = random.choice(tous)
    lignes = voisins_de(ctx, a)
    autres_ia = [h for h in tous if h != a]
    candidats = []
    for l in lignes:
        nom = l.split("(", 1)[0].split(":", 1)[0].strip()
        if nom and nom != a:
            candidats.append((nom, l))
    if not candidats and not autres_ia:
        return False
    # Une fois sur deux avec un autre habitant IA (ils pourront tous les deux en parler).
    ia = [c for c in candidats if c[0] in autres_ia]
    if ia and (random.random() < 0.5 or len(candidats) == len(ia)):
        b, ligne_b = random.choice(ia)
    elif candidats:
        b, ligne_b = random.choice(candidats)
    else:
        b = random.choice(autres_ia); ligne_b = b
    passe = [r for r in mem.get("rencontres", []) if {r.get("a"), r.get("b")} == {a, b}][-3:]
    maintenant = datetime.datetime.now()
    # Rumeur qui passe de l'un a l'autre pendant la scene (et se deforme un peu).
    transmise, de_qui, a_qui = None, None, None
    if option("rumeurs"):
        for x, y in ((a, b), (b, a)):
            r = rumeur_a_transmettre(mem, x, y)
            if r and random.random() < 0.7:
                transmise, de_qui, a_qui = r, x, y
                break
    systeme = ("Tu racontes la vie d'un village d'Animal Crossing (GameCube), comme une chronique de voisinage. "
               "Ecris en francais correct, sans emoji ni markdown.")
    message = "\n".join(filter(None, [
        f"Personnage 1 : {a}. {fiche_de(a, ctx)}",
        f"Personnage 2 : {b}. {fiche_de(b, ctx)}",
        f"Ce que {a} pense de {b} aujourd'hui : {ligne_b}",
        (f"Humeur actuelle : {a} est {humeur_de(mem, a)['humeur']} ({humeur_de(mem, a)['raison']}), "
         f"{b} est {humeur_de(mem, b)['humeur']} ({humeur_de(mem, b)['raison']}). La scene doit en tenir compte "
         "(un habitant triste ne fait pas la fete, il peut se confier ou etre console).") if option("humeur") else "",
        ("Leurs dernieres rencontres :\n" + "\n".join("- " + r["resume"] for r in passe)) if passe else "",
        " ".join(contexte_monde(ctx, a, "")[:3]),
        "Invente une petite scene qui vient d'arriver entre eux au village, sans le joueur : une discussion, un "
        "service rendu, une dispute, un malentendu, un cadeau, une moquerie, une activite (peche, cafe, "
        "jardinage...). Elle doit coller a leurs caracteres et a leur relation, et la faire evoluer un peu. "
        "Varie les situations par rapport aux rencontres precedentes.",
        "Reponds sur une seule ligne : {lien:N} puis le resume en 1 ou 2 phrases (au passe compose, 200 caracteres "
        "maximum), N de -3 a 3 = effet sur leur relation (negatif si ca s'est mal passe).",
        (f"{a} et {b} sont en couple : la scene peut etre tendre et mignonne (tout public)."
         if option("amour") and option("amour_pousse") and couple_village_de(mem, a) == b else
         (f"{a} et {b} sont tres proches et pourraient tomber amoureux. Si la scene s'y prete vraiment (rarement), "
          "ils se l'avouent timidement : ajoute alors {couple:oui} a la fin. Tout public."
          if option("amour") and option("amour_pousse") and "tres proches" in sans_accents(ligne_b)
          and peuvent_s_aimer(ctx, a, b) and not couple_village_de(mem, a) and not couple_village_de(mem, b)
          else "")),
        (f"Pendant la scene, {de_qui} raconte a {a_qui} cette rumeur : \"{transmise['connue_par'][de_qui]['version']}\". "
         f"Ajoute a la fin {{rumeur:ce que {a_qui} en a retenu, en une phrase, un peu deforme selon son caractere "
         f"(exagere, adouci ou mal compris)}} et {{croit:oui}} ou {{croit:non}} selon que {a_qui} y croit.")
        if transmise else
        ("Si la scene est croustillante (dispute, secret, malentendu...), ajoute a la fin {rumeur:le potin qu'un "
         "voisin pourrait en tirer, en une phrase} ; sinon rien." if option("rumeurs") else ""),
    ]))
    texte, modele = appeler_avec_repli(cle, modeles, systeme, message)
    if not texte:
        return False
    texte = " ".join(texte.split())
    m_rum = RUMEUR_TAG.search(texte)
    m_croit = CROIT_TAG.search(texte)
    if m_rum and option("rumeurs"):
        version = " ".join(m_rum.group(1).split())[:200]
        if transmise and version:
            transmise["connue_par"][a_qui] = {"version": version, "de": de_qui,
                                             "croit": not (m_croit and m_croit.group(1).lower() in ("non", "no")),
                                             "quand": maintenant.isoformat(timespec="minutes")}
            sauver_memoire(mem)
            log(f"Rumeur : {de_qui} -> {a_qui} : {version}")
        elif version:
            r = nouvelle_rumeur(mem, version, a, T("ce qu'il a vecu", "their own experience"), "rencontre")
            if r:
                r["connue_par"][b] = {"version": version, "de": T("ce qu'il a vecu", "their own experience"), "croit": True,
                                      "quand": maintenant.isoformat(timespec="minutes")}
    m_couple = COUPLE_TAG.search(texte)
    if (m_couple and m_couple.group(1).lower() in ("oui", "yes") and option("amour") and option("amour_pousse")
            and peuvent_s_aimer(ctx, a, b) and not couple_village_de(mem, a) and not couple_village_de(mem, b)):
        mem.setdefault("couples_village", []).append([a, b])
        log(f"Amour : {a} et {b} sont en couple !")
        changer_humeur(mem, a, "ravi", T(f"en couple avec {b}", f"in love with {b}"))
        changer_humeur(mem, b, "ravi", T(f"en couple avec {a}", f"in love with {a}"))
        if option("rumeurs"):
            r = nouvelle_rumeur(mem, T(f"{a} et {b} sont en couple !", f"{a} and {b} are a couple!"), a, T("son coeur", "their heart"), "amour")
            if r:
                r["connue_par"][b] = {"version": r["texte"], "de": T("son coeur", "their heart"), "croit": True,
                                      "quand": maintenant.isoformat(timespec="minutes")}
        sauver_memoire(mem)
    m = re.search(r"\{\s*lien\s*:\s*([+-]?\d+)\s*\}", texte, re.IGNORECASE)
    points = max(-3, min(3, int(m.group(1)))) if m else 0
    resume = re.sub(r"\{[^}]*\}", "", texte).strip(" |")[:260]
    if not resume:
        return False
    mem.setdefault("rencontres", []).append({
        "date": maintenant.isoformat(timespec="minutes"), "a": a, "b": b, "resume": resume, "effet": points,
    })
    mem["rencontres"] = mem["rencontres"][-60:]
    sauver_memoire(mem)
    ecrire_lien(a, b, points, True)
    log(f"Rencontre {a} / {b} ({modele}) : {resume} -> lien {points:+d}")
    if points >= 2:
        changer_humeur(mem, a, "joyeux", T(f"un bon moment avec {b}", f"a nice time with {b}"), faible=True)
        changer_humeur(mem, b, "joyeux", T(f"un bon moment avec {a}", f"a nice time with {a}"), faible=True)
    elif points <= -2:
        changer_humeur(mem, a, "agacé", T(f"une dispute avec {b}", f"an argument with {b}"), faible=True)
        changer_humeur(mem, b, "agacé", T(f"une dispute avec {a}", f"an argument with {a}"), faible=True)
    # Les repliques d'ouverture deja pretes ne connaissent pas cette scene : on les refait.
    for h in (a, b):
        if h in tous and os.path.exists(fichier("replique", h)):
            os.remove(fichier("replique", h))
    return True


# ---------------------------------------------------------------------------------------------
# Livre du village (livre.json, affiche par le jeu dans Mods > Livre) : pour chaque habitant et
# chaque joueur, un resume de leurs conversations, ce que l'habitant a retenu du joueur, son
# humeur envers lui ; plus la chronique des rencontres entre voisins.
# ---------------------------------------------------------------------------------------------
LIVRE = os.path.join(ICI, "livre.json")
LIVRE_SEUIL = 8  # nouvelles lignes de conversation avant de refaire un resume


def extraire_json(texte):
    texte = texte.strip()
    if texte.startswith("```"):
        texte = texte.strip("`")
        texte = texte[texte.find("{"):]
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut < 0 or fin <= debut:
        return None
    try:
        return json.loads(texte[debut:fin + 1])
    except ValueError:
        return None


def resumer(cle, modeles, mem, habitant, joueur):
    """Met a jour le resume habitant/joueur si assez de nouvelles lignes ; True si un resume a ete fait."""
    lignes = [r for r in mem["repliques"] if r.get("habitant", "Kiki") == habitant
              and (r.get("joueur") or joueur) == joueur]
    livre = mem.setdefault("livre", {}).setdefault(habitant, {}).setdefault(joueur, {})
    if len(lignes) - livre.get("lignes", 0) < LIVRE_SEUIL:
        return False
    extrait = historique(mem, habitant, joueur, n=60)
    systeme = ("Tu tiens le carnet de souvenirs d'un village d'Animal Crossing. Tu ecris en francais soigne, "
               "chaleureux, sans emoji. Tu reponds UNIQUEMENT par un objet JSON valide.")
    message = "\n".join([
        f"Habitant : {habitant}. Joueur : {joueur}.",
        f"Resume precedent : {livre.get('resume', '(aucun)')}",
        f"Souvenirs precedents : {json.dumps(livre.get('souvenirs', []), ensure_ascii=False)}",
        "Conversations (de la plus ancienne a la plus recente) :",
        *extrait,
        "",
        "Ecris ce JSON :",
        '{"resume": "4 a 6 phrases qui racontent l\'histoire de leurs conversations (sujets, moments marquants, '
        'evolution), au passe, du point de vue d\'un narrateur",',
        ' "souvenirs": ["3 a 6 choses precises que ' + habitant + ' a retenues sur ' + joueur +
        ' (gouts, projets, confidences...), chacune en une courte phrase"],',
        ' "humeur": "une phrase : ce que ' + habitant + ' pense de ' + joueur + ' en ce moment",',
        ' "sujets": ["3 a 5 mots-cles des sujets abordes"]}',
    ])
    texte, modele = appeler_avec_repli(cle, modeles, systeme, message)
    donnees = extraire_json(texte or "")
    if not donnees or not donnees.get("resume"):
        log(f"Resume de {habitant} pour le livre : echec, nouvel essai plus tard")
        livre["lignes"] = len(lignes) - LIVRE_SEUIL + 1  # on reessaiera apres la prochaine ligne
        return False
    livre.update({
        "resume": str(donnees.get("resume", ""))[:900],
        "souvenirs": [str(x)[:160] for x in donnees.get("souvenirs", [])][:6],
        "humeur": str(donnees.get("humeur", ""))[:220],
        "sujets": [str(x)[:40] for x in donnees.get("sujets", [])][:5],
        "lignes": len(lignes),
        "maj": datetime.datetime.now().strftime(T("%d/%m %Hh%M", "%m/%d %H:%M")),
    })
    sauver_memoire(mem)
    log(f"Livre : resume de {habitant} avec {joueur} mis a jour ({modele})")
    return True


def ecrire_livre(mem, cfg):
    """livre.json pour le jeu (ile chargee), recalcule a chaque changement."""
    ile = lire_habitants_jeu()[0] or ""
    habs = {}
    for r in mem["repliques"]:
        h = r.get("habitant", "Kiki")
        j = r.get("joueur") or ""
        if not j or r.get("qui") == "fin":
            continue
        e = habs.setdefault(h, {}).setdefault(j, {"echanges": 0, "derniere": "", "citation": ""})
        if r.get("qui") == "joueur":
            e["echanges"] += 1
        else:
            e["citation"] = sans_emotions(r["texte"]).replace("{joueur}", j).replace("{tic}", "").replace(" | ", " ")
        e["derniere"] = r.get("date", "")
    for h, joueurs in mem.get("livre", {}).items():
        for j, d in joueurs.items():
            e = habs.setdefault(h, {}).setdefault(j, {"echanges": 0, "derniere": "", "citation": ""})
            for k in ("resume", "souvenirs", "humeur", "sujets", "maj"):
                if k in d:
                    e[k] = d[k]
    for joueurs in habs.values():
        for e in joueurs.values():
            if e.get("derniere"):
                try:
                    e["derniere"] = datetime.datetime.fromisoformat(e["derniere"]).strftime(T("%d/%m à %Hh%M", "%m/%d at %H:%M"))
                except ValueError:
                    pass
    livre = {
        "ile": ile,
        "maj": datetime.datetime.now().strftime(T("%d/%m à %Hh%M", "%m/%d at %H:%M")),
        "ia": habitants(cfg),
        "anniversaires": {h: date_texte(*anniversaire_habitant(h)) for h in habitants(cfg)},
        "quetes": {j: {h: {"objet": q.get("objet", ""), "code": q.get("code", 0), "etat": q.get("etat", "")}
                       for h, q in qs.items() if q.get("etat") in ("en_cours", "faite")}
                   for j, qs in mem.get("quetes", {}).items()},
        "quetes_faites": mem.get("quetes_faites", {}),
        "album": {j: list(reversed(pages[-ALBUM_MAX:])) for j, pages in mem.get("album", {}).items()},
        "journaux": {h: [{"date": p.get("date", ""), "texte": p.get("texte", ""), "humeur": p.get("humeur", "")}
                         for p in reversed(pages[-7:])] for h, pages in mem.get("journaux", {}).items()},
        "habitants": habs,
        "humeurs": ({h: {"humeur": humeur_de(mem, h)["humeur"], "raison": humeur_de(mem, h)["raison"]}
                     for h in habitants(cfg)} if option("humeur") else {}),
        "amour": ({j: {h: st.get("etat", "") for h, st in hs.items()} for j, hs in mem.get("amour", {}).items()}
                  if option("amour") else {}),
        "couples": mem.get("couples_village", []) if option("amour") and option("amour_pousse") else [],
        "rumeurs": ([{"texte": r["texte"], "origine": r.get("origine", ""),
                      "nee": datetime.datetime.fromisoformat(r["nee"]).strftime(T("%d/%m %Hh%M", "%m/%d %H:%M")) if r.get("nee") else "",
                      "connue_par": [{"habitant": h, "version": v.get("version", ""), "de": v.get("de", ""),
                                      "croit": v.get("croit", True)} for h, v in r.get("connue_par", {}).items()]}
                     for r in mem.get("rumeurs", [])[-15:]] if option("rumeurs") else []),
        "rencontres": [
            {"date": datetime.datetime.fromisoformat(r["date"]).strftime(T("%d/%m %Hh%M", "%m/%d %H:%M")) if r.get("date") else "",
             "a": r.get("a"), "b": r.get("b"), "resume": r.get("resume"), "effet": r.get("effet", 0)}
            for r in mem.get("rencontres", [])[-40:]
        ],
    }
    contenu = json.dumps(livre, ensure_ascii=False, indent=1)
    if os.path.exists(LIVRE):
        with open(LIVRE, encoding="utf-8") as f:
            if f.read() == contenu:
                return
    tmp = LIVRE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(contenu)
    os.replace(tmp, LIVRE)


# ---------------------------------------------------------------------------------------------
# Liens de depart : au debut, le jeu met tous les liens entre habitants a "neutre". Une seule fois
# par ile, on leur donne des affinites selon leurs caracteres (+ un peu de hasard), comme des
# voisins qui se connaissent deja : certains s'adorent, d'autres ne se supportent pas.
# ---------------------------------------------------------------------------------------------
AFFINITES = {  # ce que le caractere de la ligne pense de celui de la colonne (-2 a +2)
    "normale":   {"normale": 1, "chipie": 2, "paresseux": 2, "sportif": -1, "grincheux": 0, "snob": 1},
    "chipie":    {"normale": 2, "chipie": 1, "paresseux": 1, "sportif": 2, "grincheux": -2, "snob": -1},
    "paresseux": {"normale": 2, "chipie": 1, "paresseux": 1, "sportif": -2, "grincheux": 1, "snob": -1},
    "sportif":   {"normale": -1, "chipie": 2, "paresseux": -2, "sportif": 1, "grincheux": 0, "snob": -1},
    "grincheux": {"normale": 0, "chipie": -2, "paresseux": 1, "sportif": -1, "grincheux": 1, "snob": 2},
    "snob":      {"normale": 1, "chipie": -1, "paresseux": -1, "sportif": -1, "grincheux": 2, "snob": 1},
}


def semer_liens(mem):
    """Une fois par ile : liens de depart varies (ecrits dans liens.txt, appliques par le jeu)."""
    if mem.get("liens_initiaux_v2"):
        return
    ile, _, liste = lire_habitants_jeu()
    if not ile or len(liste) < 2:
        return
    graine = random.Random(f"{ile}-{len(liste)}")
    lignes = 0
    resume = []
    for i, (a, pa) in enumerate(liste):
        for b, pb in liste[i + 1:]:
            commun = graine.gauss(0, 18)  # leur histoire commune (meme sens pour les deux)
            for x, px, y, py in ((a, pa, b, pb), (b, pb, a, pa)):
                d = 15 * AFFINITES.get(px, {}).get(py, 0) + commun + graine.gauss(0, 10)
                d = int(round(max(-90, min(90, d)) / 10))  # en points de 10
                if d:
                    resume.append(f"{x}->{y} {d * 10:+d}")
                while d:
                    pas = max(-3, min(3, d))
                    ecrire_lien(x, y, pas, False)
                    d -= pas
                    lignes += 1
    mem["liens_initiaux_v2"] = datetime.datetime.now().isoformat(timespec="minutes")
    sauver_memoire(mem)
    log(f"Liens de depart entre habitants ({ile}) : " + ", ".join(resume))


def generer(cle, modeles, cfg, mem, question=None, habitant=None):
    """Le 1er modele (rapide) est reessaye 3 fois s'il est surcharge (503, 429, delai depasse),
    avant de passer aux suivants : une surcharge passagere ne doit pas tout ralentir."""
    ctx = lire_cles_valeurs(CONTEXTE)
    systeme, message = construire_prompt(cfg, ctx, mem, question, habitant)
    derniere_erreur = None
    for rang, modele in enumerate(modeles):
        essais = 3 if rang == 0 else 1
        for essai in range(essais):
            t0 = time.time()
            passager = True
            try:
                texte = nettoyer(appeler_gemini(cle, modele, systeme, message, delai=5 if rang == 0 else 8))
                if texte:
                    log(f"Nouvelle replique de {habitant or habitants(cfg)[0]} ({modele}, {time.time() - t0:.1f} s) : {texte}")
                    ECHECS_D_AFFILEE[0] = 0
                    return texte
                derniere_erreur = f"{modele} : reponse vide"
            except urllib.error.HTTPError as e:
                corps = e.read().decode("utf-8", "replace")
                detail = " ".join(corps.split())[:200]
                derniere_erreur = f"{modele} : HTTP {e.code} {detail}"
                if e.code in (401, 403):
                    log("Cle Gemini refusee : " + detail)
                    return None
                passager = e.code in (429, 500, 502, 503, 504)
                if e.code == 429:
                    # Quota de la minute epuise : reessayer tout de suite ne fait que le gaspiller.
                    # On met le travail de fond en pause pour garder les appels pour les questions du joueur.
                    m_delai = re.search(r'"retryDelay"\s*:\s*"(\d+)', corps)
                    pause = min(60, max(15, int(m_delai.group(1)) if m_delai else 30))
                    QUOTA_PAUSE[0] = max(QUOTA_PAUSE[0], time.time() + pause)
                    log(f"{modele} : quota de la minute atteint, travail de fond en pause {pause} s")
                    break
            except Exception as e:  # reseau, delai depasse...
                derniere_erreur = f"{modele} : {e}"
            log(f"{modele} n'a pas repondu (essai {essai + 1}, {time.time() - t0:.1f} s) : {derniere_erreur}")
            if not passager:
                break
            if essai + 1 < essais:
                time.sleep(0.5 * (essai + 1))
    log("Echec de generation (" + str(derniere_erreur) + ")")
    ECHECS_D_AFFILEE[0] += 1
    return None

def deja_lance():
    """Un seul cerveau a la fois : deux fenetres ouvertes se volent les repliques et les questions."""
    import socket
    global VERROU
    VERROU = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        VERROU.bind(("127.0.0.1", 47613))
        VERROU.listen(1)
        return False
    except OSError:
        return True


def main():
    if deja_lance():
        log("Un autre cerveau tourne deja (une autre fenetre est ouverte) : ferme-la ou garde-la, celle-ci s'arrete.")
        time.sleep(5)
        sys.exit(1)
    cle = trouver_cle()
    if not cle:
        log("Pas de cle Gemini : mets le fichier cle-gemini.txt dans " + ICI)
        sys.exit(1)
    cfg = lire_cles_valeurs(CONFIG)
    modeles = [m.strip() for m in cfg.get("modele", "").split(",") if m.strip()] or MODELES_PAR_DEFAUT
    memoire_actuelle = choisir_memoire()
    mem = charger_memoire(memoire_actuelle)
    log(f"Cerveau de {cfg.get('habitant', 'Kiki')} pret. Modeles essayes : {', '.join(modeles)}")
    log("Laisse cette fenetre ouverte pendant que tu joues (Ctrl+C pour arreter).")
    if habitants(cfg):
        migrer_anciens_fichiers(habitants(cfg)[0])
    attente = 2
    prochaine_rencontre = time.time() + 120
    prochain_livre = time.time() + 5
    prochain_journal = time.time() + 60
    prochain_album = time.time() + 90
    prochaine_reserve = time.time() + 150
    while True:
        try:
            cfg = lire_cles_valeurs(CONFIG)
            # Autre ile chargee dans le jeu : on change de memoire.
            chemin = choisir_memoire()
            if chemin != memoire_actuelle:
                memoire_actuelle = chemin
                mem = charger_memoire(chemin)
                log(f"Ile chargee : memoire {os.path.basename(chemin)} ({len(mem['repliques'])} repliques)")
            tous = habitants(cfg)
            if not tous:  # mode "tous" : on attend que le jeu ait charge une partie
                time.sleep(1)
                continue
            semer_liens(mem)
            if mem.get("langue", "fr") != langue():
                # Langue changee dans le menu Mods : les ouvertures deja pretes sont dans l'ancienne langue.
                mem["langue"] = langue()
                sauver_memoire(mem)
                for habitant in tous:
                    if os.path.exists(fichier("replique", habitant)):
                        os.remove(fichier("replique", habitant))
                log(f"Langue des habitants : {T('francais', 'anglais')}")
            fait = False
            # D'abord les questions du joueur (et les repliques dites), pour tous les habitants.
            for habitant in tous:
                if traiter_habitant(cle, modeles, cfg, mem, habitant, fond=False):
                    fait = True
            cadeaux_livres(mem)
            lire_actions(mem)
            if fait or question_en_attente():
                continue
            if not jeu_actif():  # jeu ferme ou sur l'ecran titre : aucun appel de fond
                time.sleep(1)
                continue
            maj_quetes(mem)
            visites(mem, cfg)
            cadeaux_anniversaire(mem, cfg)
            if envoyer_cadeaux(cle, modeles, mem):  # promesses tenues en priorite sur le reste
                continue
            if lettre_spontanee(cle, modeles, mem, cfg):
                continue
            for habitant in tous:
                if traiter_habitant(cle, modeles, cfg, mem, habitant):
                    fait = True
                    break  # un appel de fond a la fois, puis on revient voir les questions
            # Rencontres entre voisins : config "rencontre" en minutes (0 = jamais), seulement si on joue
            # (le jeu a ecrit contexte.txt dans l'heure).
            minutes = float(cfg.get("rencontre", "12") or 0)
            # Livre : un resume a la fois, quand rien d'autre n'est en cours.
            if not fait and time.time() >= prochain_livre:
                prochain_livre = time.time() + 20
                ctx_livre = lire_cles_valeurs(CONTEXTE)
                joueur = ctx_livre.get("joueur", "")
                if joueur:
                    # Sentiments a jour meme sans discussion (amitie changee par le jeu ou ajout-amitie.txt) :
                    # un beguin ou une declaration retombe si l'amitie chute, le livre suit.
                    for habitant in tous:
                        maj_amour(mem, ctx_livre, habitant, joueur)
                    for habitant in tous:
                        if resumer(cle, modeles, mem, habitant, joueur):
                            break
                ecrire_livre(mem, cfg)
            # Journal intime : une page par habitant et par jour de jeu, sans se presser.
            if not fait and time.time() >= prochain_journal:
                prochain_journal = time.time() + 240
                if ecrire_journal(cle, modeles, mem, cfg):
                    ecrire_livre(mem, cfg)
            # Mode economie : reserve de repliques passe-partout, preparee quand Gemini va bien.
            if not fait and time.time() >= prochaine_reserve:
                prochaine_reserve = time.time() + 300
                if economie(cfg) and not ia_saturee():
                    preparer_reserve(cle, modeles, cfg, mem)
            # Album de souvenirs : la phrase marquante de la journee avec le joueur.
            if not fait and time.time() >= prochain_album:
                prochain_album = time.time() + 180
                if ecrire_album(cle, modeles, mem):
                    ecrire_livre(mem, cfg)
            if minutes > 0 and time.time() >= prochaine_rencontre:
                prochaine_rencontre = time.time() + minutes * 60 * random.uniform(0.7, 1.3)
                if os.path.exists(CONTEXTE) and time.time() - os.path.getmtime(CONTEXTE) < 3600:
                    rencontre(cle, modeles, cfg, mem)
            time.sleep(0.1)
        except KeyboardInterrupt:
            log("Arret du cerveau.")
            return
        except EchecGeneration:
            attente = min(attente * 2, 60)  # on reessaie plus tard
            log(f"Nouvel essai dans {attente} s")
            time.sleep(attente)
            continue
        except OSError as e:  # fichier pris par le jeu au meme moment : on reessaie
            log(f"Fichier occupe ({e}), nouvel essai")
            time.sleep(0.5)
        attente = 2


# ---------------------------------------------------------------------------------------------
# Le monde autour des habitants : date du JEU (pas celle du PC), saison, fetes du calendrier du jeu,
# anniversaire du joueur (renseigne dans sa partie) et anniversaire de chaque habitant (invente,
# fixe pour toujours grace a son nom). Le jeu ecrit monde.txt toutes les 30 s.
# ---------------------------------------------------------------------------------------------
MONDE = os.path.join(ICI, "monde.txt")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"]
MOIS_ANGLAIS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                "November", "December"]
JOURS_ANGLAIS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
FETES = {
    "nouvel_an": "le jour de l'An : tout le monde se souhaite une bonne annee",
    "kamakura": "un igloo (kamakura) a ete construit au village, quelqu'un y attend les visiteurs",
    "marmotte": "le jour de la marmotte : on se demande si l'hiver va durer",
    "saint_valentin": "la Saint-Valentin : on pense a ceux qu'on aime, les habitants envoient des cartes",
    "fete_sportive": "la fete sportive : courses, lancer de balles, tir a la corde et gym sur la place",
    "poisson_avril": "le 1er avril : les habitants adorent faire des blagues (tu peux en faire une, gentiment)",
    "cerisiers": "la fete des cerisiers en fleurs : pique-nique et petales partout",
    "jour_nature": "le jour de la nature : on plante des arbres et des fleurs",
    "grand_menage": "le grand menage de printemps",
    "fete_meres": "la fete des meres",
    "remise_diplomes": "le jour de la remise des diplomes",
    "fete_peres": "la fete des peres",
    "concours_peche": "le concours de peche du village : qui attrapera le plus gros poisson ?",
    "fete_village": "la fete du village",
    "feux_artifice": "le feu d'artifice du soir sur la place",
    "gym_matin": "la gym du matin sur la place, a 6h",
    "etoiles_filantes": "la nuit des etoiles filantes : on fait des voeux",
    "jour_fondateurs": "le jour des fondateurs du village",
    "fete_travail": "la fete du travail",
    "pleine_lune": "la fete de la pleine lune : on admire la lune en mangeant des gateaux",
    "jour_explorateurs": "le jour des explorateurs",
    "champignons": "la saison des champignons en foret",
    "halloween": "Halloween : costumes, citrouilles, bonbons ou blagues",
    "jour_maire": "le jour du maire",
    "jour_agents": "le jour des agents de police",
    "fete_recoltes": "la fete des recoltes : un grand repas au village",
    "soldes": "le jour des soldes au magasin",
    "jour_neige": "le jour de la neige",
    "bonhommes_neige": "la saison des bonshommes de neige",
    "noel": "la veille de Noel : le renne Jingle distribue des cadeaux",
    "reveillon": "le reveillon du Nouvel An : compte a rebours sur la place a minuit",
    "kk_slider": "Kéké Laglisse joue de la guitare a la gare ce soir",
    "loterie": "la loterie au magasin",
    "navets": "Porcelette vend des navets ce matin",
    "voyante": "une voyante est de passage au village",
    "gyroide": "",
    "anniversaire_joueur": "",
}
SAISONS = [
    ((12, 1), "hiver", "froid, neige possible, on boit du chocolat chaud ; peu d'insectes, poissons d'hiver"),
    ((3, 1), "printemps", "fleurs, cerisiers, nouvelles pousses, les insectes reviennent"),
    ((6, 1), "ete", "chaleur, cigales, baignade interdite mais peche et insectes en pagaille, feux d'artifice"),
    ((9, 1), "automne", "feuilles mortes, champignons, recoltes, soirees plus fraiches"),
]


def lire_monde():
    """monde.txt (date du jeu) s'il est recent, sinon la date du PC."""
    m = {}
    if os.path.exists(MONDE) and time.time() - os.path.getmtime(MONDE) < 3600:
        m = lire_cles_valeurs(MONDE)
    n = datetime.datetime.now()
    try:
        mois, jour = int(m.get("mois", n.month)), int(m.get("jour", n.day))
        annee, heure = int(m.get("annee", n.year)), int(m.get("heure", n.hour))
        sem = int(m.get("jour_semaine", (n.weekday() + 1) % 7))
    except ValueError:
        mois, jour, annee, heure, sem = n.month, n.day, n.year, n.hour, (n.weekday() + 1) % 7
    fetes = [f for f in m.get("fetes", "").split(",") if f.strip()]
    anniv = None
    am = re.match(r"(\d+)/(\d+)", m.get("anniversaire_joueur", ""))
    if am:
        anniv = (int(am.group(2)), int(am.group(1)))  # (mois, jour)
    return {"annee": annee, "mois": mois, "jour": jour, "heure": heure, "jour_semaine": sem, "fetes": fetes,
            "anniv_joueur": anniv}


def saison_de(mois):
    if mois in (12, 1, 2):
        return SAISONS[0]
    if mois in (3, 4, 5):
        return SAISONS[1]
    if mois in (6, 7, 8):
        return SAISONS[2]
    return SAISONS[3]


def anniversaire_habitant(habitant):
    """Anniversaire invente mais fixe : (mois, jour)."""
    h = zlib.crc32(("anniv-" + habitant).encode("utf-8"))
    mois = h % 12 + 1
    jour = (h // 12) % 28 + 1
    return mois, jour


def jours_avant(monde, mois, jour):
    """Nombre de jours avant la prochaine date (mois, jour), 0 = aujourd'hui."""
    try:
        today = datetime.date(monde["annee"], monde["mois"], monde["jour"])
    except ValueError:
        today = datetime.date.today()
    for an in (today.year, today.year + 1):
        try:
            d = datetime.date(an, mois, jour)
        except ValueError:
            d = datetime.date(an, mois, 28)
        if d >= today:
            return (d - today).days
    return 365


def nom_jour(n):
    return T(JOURS, JOURS_ANGLAIS)[n % 7]


def date_texte(mois, jour):
    if anglais():
        return f"{MOIS_ANGLAIS[mois - 1]} {jour}"
    return f"{jour}{'er' if jour == 1 else ''} {MOIS[mois - 1]}"


def contexte_monde(ctx, habitant, joueur, monde=None):
    """Lignes de contexte : date du jeu, saison, fetes, anniversaires."""
    monde = monde or lire_monde()
    nom_saison, ambiance = saison_de(monde["mois"])[1:]
    out = [f"Nous sommes le {nom_jour(monde['jour_semaine'])} {date_texte(monde['mois'], monde['jour'])} "
           f"({nom_saison}) et il est {monde['heure']}h au village.",
           f"Meteo au village : {ctx.get('meteo', 'beau temps')}. Ambiance de saison : {ambiance}."]
    aujourd_hui = [FETES[f] for f in monde["fetes"] if not f.startswith("bientot_") and FETES.get(f)]
    bientot = [FETES[f[len("bientot_"):]] for f in monde["fetes"]
               if f.startswith("bientot_") and FETES.get(f[len("bientot_"):])]
    if aujourd_hui:
        out.append("Aujourd'hui au village : " + " ; ".join(dict.fromkeys(aujourd_hui)) + ". Tu peux en parler, "
                   "dire si tu y vas, ce que tu en penses ou ce que tu prepares.")
    if bientot:
        out.append("Bientot au village : " + " ; ".join(dict.fromkeys(bientot)) + " (tout le monde en parle).")
    m, j = anniversaire_habitant(habitant)
    n = jours_avant(monde, m, j)
    a = amitie_de(ctx, habitant)
    fache = a is not None and a < 0
    if fache:
        # Fache contre le joueur : pas d'enthousiasme ni de confidences, meme un jour de fete.
        if n == 0:
            out.append(f"C'est ton anniversaire aujourd'hui ({date_texte(m, j)}), mais tu es fache(e) contre "
                       f"{joueur or 'le joueur'} : tu n'as aucune envie d'en parler avec lui. S'il te le souhaite, "
                       "reponds froidement ou avec un merci du bout des levres.")
        else:
            out.append(f"Ton anniversaire est le {date_texte(m, j)} : tu ne le diras pas a quelqu'un contre qui tu es fache(e).")
        out.append("Tu es fache(e) contre lui : ne te montre pas enthousiaste avec lui, meme pour une fete ou une "
                   "bonne nouvelle. Ta rancune passe avant tout.")
    elif n == 0:
        out.append(f"C'est TON anniversaire aujourd'hui ({date_texte(m, j)}) ! Tu es tout excite(e) et tu aimerais "
                   "bien qu'on te le souhaite (fais-le comprendre si le joueur ne l'a pas encore fait).")
    elif n <= 5 and (a is None or a >= 30):
        out.append(f"Ton anniversaire approche : le {date_texte(m, j)} (dans {n} jour{'s' if n > 1 else ''}). "
                   "Tu peux y faire allusion.")
    else:
        out.append(f"Ton anniversaire est le {date_texte(m, j)} (dis-le si on te le demande).")
    if monde["anniv_joueur"] and joueur:
        mj, jj = monde["anniv_joueur"]
        nj = jours_avant(monde, mj, jj)
        if fache:
            pass  # fache : il ne lui souhaite rien
        elif nj == 0 or "anniversaire_joueur" in monde["fetes"]:
            out.append(f"C'est l'anniversaire de {joueur} aujourd'hui ! Souhaite-le-lui chaleureusement (une seule fois, "
                       "si ce n'est pas deja fait dans vos derniers echanges).")
        elif nj <= 3 and a is not None and a >= 30:
            out.append(f"L'anniversaire de {joueur} est dans {nj} jour{'s' if nj > 1 else ''} ({date_texte(mj, jj)}) : "
                       "tu le sais et tu peux lui en parler, peut-etre lui demander ce qui lui ferait plaisir.")
    # Anniversaires des voisins IA du jour (ragots de village).
    for autre in habitants(lire_cles_valeurs(CONFIG)):
        if autre != habitant and jours_avant(monde, *anniversaire_habitant(autre)) == 0:
            out.append(f"C'est l'anniversaire de {autre} aujourd'hui (tu peux en parler).")
    return out


def cadeaux_anniversaire(mem, cfg):
    """Le jour de l'anniversaire du joueur, chaque habitant IA qui est son ami lui envoie un cadeau par la
    poste (une fois par an et par habitant)."""
    monde = lire_monde()
    ctx = lire_cles_valeurs(CONTEXTE)
    joueur = ctx.get("joueur", "")
    if not joueur or not monde["anniv_joueur"]:
        return False
    if jours_avant(monde, *monde["anniv_joueur"]) != 0 and "anniversaire_joueur" not in monde["fetes"]:
        return False
    faits = mem.setdefault("anniversaires_fetes", {})
    for habitant in habitants(cfg):
        a = amitie_de(ctx, habitant)
        cle_ = f"{joueur}|{habitant}"
        if a is None or a < 30 or faits.get(cle_) == monde["annee"]:
            continue
        if any(c["habitant"] == habitant and c["joueur"] == joueur for c in mem.get("cadeaux_en_attente", [])):
            continue  # un autre cadeau est deja en route : on attend qu'il soit parti
        faits[cle_] = monde["annee"]
        objet = "bonbon" if a < 50 else random.choice(["meuble", "vetement", "bonbon"])
        promettre_cadeau(mem, cfg, habitant, joueur, objet, "Joyeux anniversaire !", "")
        for c in mem.get("cadeaux_en_attente", []):
            if c["habitant"] == habitant and c["joueur"] == joueur and c.get("promesse") == "Joyeux anniversaire !":
                c["anniversaire"] = True
        sauver_memoire(mem)
        return True
    return False


# ---------------------------------------------------------------------------------------------
# Petites quetes : un habitant demande au joueur de lui apporter un objet. Le joueur le lui donne
# depuis la fenetre de discussion (raccourci « Donner : ... ») ; le jeu ecrit quete-donnee-<slug>.txt,
# l'habitant le remercie, gagne en amitie et envoie un cadeau par la poste.
# ---------------------------------------------------------------------------------------------
QUETES_OBJETS = [  # (code compris par le jeu, nom, mois possibles ou None)
    (0, "une pomme", None), (1, "des cerises", None), (2, "une poire", None), (3, "une pêche", None),
    (4, "une orange", None), (5, "un champignon", {11}), (20, "un poisson", None), (21, "un insecte", set(range(3, 11))),
    (22, "un coquillage", None),
]
QUETES_ANGLAIS = {"une pomme": "an apple", "des cerises": "some cherries", "une poire": "a pear", "une pêche": "a peach",
                  "une orange": "an orange", "un champignon": "a mushroom", "un poisson": "a fish",
                  "un insecte": "a bug", "un coquillage": "a shell"}


def objet_anglais(nom):
    return QUETES_ANGLAIS.get(nom, nom)


QUETE_TAG = re.compile(r"\{quete:([^}]*)\}", re.IGNORECASE)
QUETE_DUREE = 2 * 24 * 3600  # au bout de 2 jours sans l'objet, l'habitant laisse tomber


def quete_de(mem, joueur, habitant):
    return mem.setdefault("quetes", {}).setdefault(joueur, {}).get(habitant)


def objets_possibles(mois):
    return [(c, nom) for c, nom, m in QUETES_OBJETS if m is None or mois in m]


def trouver_objet(texte):
    t = sans_accents(texte.lower())
    for c, nom, _ in QUETES_OBJETS:
        mot = sans_accents(nom.split(" ", 1)[1]).rstrip("s")
        if mot in t:
            return c, nom
        if anglais() and re.search(r"\b" + {"some cherries": "cherr"}.get(objet_anglais(nom), objet_anglais(nom).split(" ", 1)[1]), t):
            return c, nom
    return None


def lancer_quete(mem, joueur, habitant, code, nom, etat="en_cours"):
    mem["quetes"][joueur][habitant] = {"code": code, "objet": nom, "etat": etat, "depuis": time.time()}
    sauver_memoire(mem)
    log(f"Petite quete : {habitant} demande {nom} a {joueur} ({etat})")


def maj_quetes(mem):
    """Quetes trop anciennes : l'habitant laisse tomber (un peu decu)."""
    for joueur, qs in mem.get("quetes", {}).items():
        for habitant, q in qs.items():
            if q.get("etat") == "en_cours" and time.time() - q.get("depuis", 0) > QUETE_DUREE:
                q.update({"etat": "oubliee", "depuis": time.time()})
                log(f"Petite quete : {habitant} a laisse tomber ({q['objet']})")


def quete_donnee(mem, cfg, habitant):
    """Le jeu a ecrit quete-donnee-<slug>.txt : le joueur a donne l'objet demande."""
    f = fichier("quete-donnee", habitant)
    if not os.path.exists(f):
        return
    d = lire_cles_valeurs(f)
    os.remove(f)
    joueur = d.get("joueur", "") or lire_cles_valeurs(CONTEXTE).get("joueur", "")
    q = quete_de(mem, joueur, habitant)
    if not q:
        return
    q.update({"etat": "faite", "depuis": time.time(), "remercie": False})
    mem.setdefault("quetes_faites", {}).setdefault(joueur, {})
    mem["quetes_faites"][joueur][habitant] = mem["quetes_faites"][joueur].get(habitant, 0) + 1
    changer_humeur(mem, habitant, "ravi", T(f"{joueur} lui a apporte {q['objet']}", f"{joueur} brought {objet_anglais(q['objet'])}"))
    # Amitie : +5 (le jeu l'applique via ajout-amitie.txt). Fache : le service le ramene en positif (+5 au moins).
    a = amitie_de(lire_cles_valeurs(CONTEXTE), habitant)
    bonus = max(5, -a + 5) if a is not None and a < 0 else 5
    if bonus > 5:
        log(f"Reconciliation : le service rendu ramene {habitant} en positif ({bonus:+d})")
    ajout = os.path.join(ICI, "ajout-amitie.txt")
    with open(ajout, "a", encoding="utf-8") as fa:
        fa.write(f"{habitant} = +{bonus}\n")
    objet = random.choice(["meuble", "vetement", "tapis", "papier peint", "bonbon"])
    promettre_cadeau(mem, cfg, habitant, joueur, objet, f"Merci pour {q['objet']} !", "")
    for c in mem.get("cadeaux_en_attente", []):
        if c["habitant"] == habitant and c["joueur"] == joueur and c.get("promesse", "").startswith("Merci pour"):
            c["quete"] = q["objet"]
    sauver_memoire(mem)
    log(f"Petite quete reussie : {joueur} a apporte {q['objet']} a {habitant}")


def contexte_quete(mem, ctx, habitant, joueur, question):
    """Lignes de prompt sur la petite quete (et decision d'en proposer une a l'ouverture)."""
    if not joueur:
        return []
    q = quete_de(mem, joueur, habitant)
    if question is None and q and q.get("etat") == "proposee":
        # Nouvelle ouverture : l'ancienne demande (jamais dite) est abandonnee.
        del mem["quetes"][joueur][habitant]
        q = None
    a = amitie_de(ctx, habitant)
    out = []
    if q and q.get("etat") == "en_cours":
        jours = int((time.time() - q.get("depuis", 0)) // 86400)
        out.append(f"Tu as demande a {joueur} de t'apporter {q['objet']}"
                   + (f" (il y a {jours} jour{'s' if jours > 1 else ''})" if jours else " (aujourd'hui)")
                   + ". Il peut te le donner avec le bouton « Donner » de la discussion. Tu peux le lui rappeler "
                   "gentiment de temps en temps, sans insister a chaque phrase.")
    elif q and q.get("etat") == "faite" and not q.get("remercie"):
        out.append(f"{joueur} vient de t'apporter {q['objet']} que tu lui avais demande : tu es ravi(e) ! Remercie-le "
                   "chaleureusement, dis ce que tu vas en faire, et annonce-lui un petit cadeau de remerciement par la poste.")
        q["remercie"] = True
    elif q and q.get("etat") == "oubliee" and not q.get("dit"):
        out.append(f"{joueur} ne t'a jamais apporte {q['objet']} que tu lui avais demande : tu es un peu decu(e), "
                   "dis-le avec ton caractere, sans en faire un drame.")
        q["dit"] = True
    elif question is None and (a is None or a >= 0):
        # Ouverture : parfois, demander un petit service (pas trop souvent).
        recent = q and time.time() - q.get("depuis", 0) < 12 * 3600
        if not recent and random.random() < 0.3:
            code, nom = random.choice(objets_possibles(lire_monde()["mois"]))
            mem["quetes"].setdefault(joueur, {})[habitant] = {"code": code, "objet": nom, "etat": "proposee",
                                                             "depuis": time.time()}
            out.append(f"Dans cette ouverture, demande-lui gentiment de t'apporter {nom} : invente une raison liee a "
                       "ta vie (une recette, ta collection, un cadeau pour un voisin, une envie...). Dis-lui qu'il "
                       "pourra te le donner la prochaine fois que vous discuterez.")
    if question is not None and not (q and q.get("etat") == "en_cours"):
        out.append("Si dans ta reponse tu demandes au joueur de t'apporter un objet, ajoute {quete:OBJET} au debut, "
                   "OBJET parmi : " + ", ".join(nom for _, nom in objets_possibles(lire_monde()["mois"])) + ".")
    return out


def quete_dite(mem, habitant, joueur):
    """La replique d'ouverture qui proposait une quete a ete dite : la quete commence."""
    q = quete_de(mem, joueur, habitant)
    if q and q.get("etat") == "proposee":
        q.update({"etat": "en_cours", "depuis": time.time()})
        log(f"Petite quete : {habitant} demande {q['objet']} a {joueur}")


# ---------------------------------------------------------------------------------------------
# Reconciliation : un habitant fache (amitie < 0) peut pardonner. Des excuses sinceres font remonter
# l'amitie (jusqu'a +8, une fois par jour), un service rendu (petite quete de reconciliation) la
# ramene en positif. Le pardon n'est vraiment accorde (et dit) qu'une fois l'amitie repassee au-dessus de 0.
# ---------------------------------------------------------------------------------------------
def pardon_possible(mem, joueur, habitant):
    return mem.setdefault("pardons", {}).setdefault(joueur, {}).get(habitant) != datetime.date.today().isoformat()


def pardon_utilise(mem, joueur, habitant):
    mem.setdefault("pardons", {}).setdefault(joueur, {})[habitant] = datetime.date.today().isoformat()


def contexte_reconciliation(mem, ctx, habitant, joueur, question):
    if not joueur:
        return []
    a = amitie_de(ctx, habitant)
    if a is None:
        return []
    fache = mem.setdefault("faches", {}).setdefault(joueur, {})
    out = []
    if a < 0:
        fache[habitant] = True
        out.append("Tu es fache(e) contre lui, mais tu n'es pas rancunier(e) pour toujours. S'il s'excuse SINCEREMENT "
                   "(il reconnait ce qu'il a fait, il est touchant), tu peux commencer a lui pardonner : "
                   + ("ecris alors {amitie:N} avec N de 4 a 8 selon la sincerite (seulement pour de vraies excuses, pas "
                      "pour une phrase banale), tout en restant un peu sur la reserve. " if pardon_possible(mem, joueur, habitant)
                      else "tu as deja accepte des excuses aujourd'hui, donc N reste entre -3 et 3. ")
                   + "S'il demande comment se faire pardonner, tu peux lui demander un service : un objet a t'apporter "
                   "(avec {quete:OBJET}). Ne dis pas encore que tu lui pardonnes completement tant que ton amitie "
                   "n'est pas repassee en positif.")
    elif fache.get(habitant) and a > 0:
        del fache[habitant]
        out.append(f"Ton amitie avec {joueur} est enfin repassee en positif : tu lui PARDONNES. Dis-le-lui avec ton "
                   "caractere (soulagement, emotion, petite taquinerie), et tournez la page.")
        changer_humeur(mem, habitant, "content", T(f"s'est reconcilie(e) avec {joueur}", f"made up with {joueur}"), faible=True)
        if option("rumeurs"):
            nouvelle_rumeur(mem, T(f"{habitant} et {joueur} se sont reconcilies.", f"{habitant} and {joueur} made up."), habitant, T("lui-meme", "the villager in person"), "action")
        log(f"Reconciliation : {habitant} pardonne a {joueur}")
    return out


# ---------------------------------------------------------------------------------------------
# Journal intime : chaque habitant IA ecrit une page par jour de jeu (a la premiere personne) sur
# sa journee, ce qu'il pense du joueur et de ses voisins. Lisible dans le Livre (page de l'habitant).
# ---------------------------------------------------------------------------------------------
JOURNAL_MAX = 14  # pages gardees par habitant


def cle_jour(monde):
    return f"{monde['annee']:04d}-{monde['mois']:02d}-{monde['jour']:02d}"


def journee_de(mem, habitant, depuis):
    """Ce qui est arrive a cet habitant depuis le debut de la journee (heure du PC)."""
    faits = []
    for r in mem["repliques"]:
        if r.get("habitant", "Kiki") == habitant and r.get("date", "") >= depuis and r.get("qui") in ("joueur", "habitant"):
            qui = r.get("joueur") or "le joueur"
            texte = sans_emotions(r["texte"]).replace("{joueur}", qui).replace("{tic}", "").replace(" | ", " ")
            faits.append(("Toi : " if r["qui"] == "habitant" else f"{qui} : ") + texte[:160])
    faits = faits[-12:]
    for r in mem.get("rencontres", []):
        if habitant in (r.get("a"), r.get("b")) and r.get("date", "") >= depuis:
            faits.append("Rencontre : " + r.get("resume", ""))
    for a in mem.get("actions", []):
        if a.get("date") == depuis[:10] and re.search(r"\b" + re.escape(habitant) + r"\b", a.get("texte", "")):
            faits.append(f"{a.get('joueur', 'Le joueur')} {a['texte']}")
    return faits


def ecrire_journal(cle, modeles, mem, cfg):
    """Une page de journal pour un habitant qui n'a pas encore ecrit aujourd'hui (jour du jeu). True si fait."""
    monde = lire_monde()
    jour = cle_jour(monde)
    ctx = lire_cles_valeurs(CONTEXTE)
    joueur = ctx.get("joueur", "")
    depuis = datetime.date.today().isoformat()
    journaux = mem.setdefault("journaux", {})
    candidats = []
    for habitant in habitants(cfg):
        pages = journaux.get(habitant, [])
        if pages and pages[-1].get("jour") == jour:
            continue
        faits = journee_de(mem, habitant, depuis)
        # Il ecrit s'il s'est passe quelque chose, ou le soir quoi qu'il arrive.
        if faits or monde["heure"] >= 19:
            candidats.append((len(faits), habitant, faits))
    if not candidats:
        return False
    candidats.sort(reverse=True)
    _, habitant, faits = candidats[0]
    hum = humeur_de(mem, habitant) if option("humeur") else None
    a = amitie_de(ctx, habitant)
    st = amour_de(mem, joueur, habitant) if joueur and option("amour") else None
    q = quete_de(mem, joueur, habitant) if joueur else None
    systeme = (f"Tu es {habitant}, un habitant d'Animal Crossing. {fiche_de(habitant, ctx)}\n"
               "Tu ecris ton journal intime, en francais correct, avec ta personnalite, ton vocabulaire et ton tic "
               "de langage. Pas d'emoji, pas de markdown, pas d'etiquette entre crochets ou accolades.")
    message = "\n".join(filter(None, [
        " ".join(contexte_monde(ctx, habitant, joueur, monde)[:3]),
        f"Ton humeur : {hum['humeur']} ({hum['raison']})." if hum else "",
        (f"Ce que tu penses de {joueur} : amitie {a} sur 100 ({ctx.get('amitie_joueur_' + slug(habitant), '')})."
         if joueur and a is not None else ""),
        f"En amour avec {joueur} : {st.get('etat')}." if st else "",
        f"Tu as demande a {joueur} de t'apporter {q['objet']} ({q.get('etat')})." if q else "",
        ("Ce qui s'est passe aujourd'hui :\n- " + "\n- ".join(faits)) if faits else
        "Il ne s'est pas passe grand-chose aujourd'hui : raconte une petite chose de ta vie au village.",
        "Rumeurs entendues : " + " ; ".join(v["version"] for _, v in rumeurs_de(mem, habitant)) if option("rumeurs") and rumeurs_de(mem, habitant) else "",
        "",
        "Ecris la page d'aujourd'hui de ton journal intime : 4 a 6 phrases, a la premiere personne, sincere et "
        "personnelle. Dis ce que tu as vraiment ressenti, tes petits secrets, ce que tu n'oserais pas dire a voix "
        "haute (sur le joueur et sur tes voisins). Commence directement par le texte (pas de date, pas de "
        "\"Cher journal\" a chaque fois). 450 caracteres maximum.",
    ]))
    texte, modele = appeler_avec_repli(cle, modeles, systeme, message)
    if not texte:
        return False
    texte = " ".join(re.sub(r"[\[{][^\]}]*[\]}]", "", texte).split()).strip()
    if len(texte) > 600:
        texte = texte[:600].rsplit(".", 1)[0] + "."
    date = f"{nom_jour(monde['jour_semaine'])} {date_texte(monde['mois'], monde['jour'])}"
    journaux.setdefault(habitant, []).append({"jour": jour, "date": date, "texte": texte,
                                              "humeur": hum["humeur"] if hum else ""})
    del journaux[habitant][:-JOURNAL_MAX]
    sauver_memoire(mem)
    log(f"Journal de {habitant} ({date}, {modele}) : {texte}")
    return True


# ---------------------------------------------------------------------------------------------
# Album de souvenirs : pour chaque jour de jeu, la phrase la plus marquante echangee entre le joueur
# et les habitants, avec une petite legende, comme une photo collee dans un album (page « Album »).
# Mise a jour dans la journee quand il y a eu assez de nouveaux echanges.
# ---------------------------------------------------------------------------------------------
ALBUM_MAX = 60
ALBUM_NOUVELLES_LIGNES = 6  # lignes echangees depuis la derniere photo avant de la refaire


def normaliser(texte):
    return " ".join(sans_accents(texte).lower().replace("’", "'").split())


def ecrire_album(cle, modeles, mem):
    monde = lire_monde()
    jour = cle_jour(monde)
    joueur = lire_cles_valeurs(CONTEXTE).get("joueur", "")
    if not joueur:
        return False
    depuis = datetime.date.today().isoformat()
    lignes = []
    for r in mem["repliques"]:
        if (r.get("joueur") or "") != joueur or r.get("date", "") < depuis or r.get("qui") not in ("joueur", "habitant"):
            continue
        texte = " ".join(sans_emotions(r["texte"]).replace("{joueur}", joueur).replace("{tic}", "")
                         .replace(" | ", " ").split())
        texte = re.sub(r"\{[^}]*\}", "", texte).strip()
        if len(texte) < 12:
            continue
        lignes.append((r.get("habitant", "Kiki"), r["qui"], texte))
    lignes = lignes[-40:]
    pages = mem.setdefault("album", {}).setdefault(joueur, [])
    derniere = pages[-1] if pages and pages[-1].get("jour") == jour else None
    if len(lignes) < 4 or (derniere and len(lignes) - derniere.get("nb", 0) < ALBUM_NOUVELLES_LIGNES
                           and derniere.get("nb", 0) <= len(lignes)):
        return False
    liste = "\n".join(f"[{i}] {joueur if q == 'joueur' else h} : {t[:220]}" for i, (h, q, t) in enumerate(lignes))
    systeme = ("Tu tiens l'album de souvenirs d'un village d'Animal Crossing. Tu reponds uniquement par un objet "
               "JSON sur une ligne, sans markdown.")
    message = (f"Voici les phrases echangees aujourd'hui entre {joueur} et les habitants :\n{liste}\n\n"
               "Choisis LA phrase la plus marquante de la journee (drole, touchante, surprenante ou importante pour "
               "leur amitie). Reponds : {\"n\": numero, \"extrait\": \"un extrait EXACT de cette phrase, une ou deux "
               "phrases, 160 caracteres maximum\", \"legende\": \"une legende de photo en " + T("francais", "anglais") + ", 3e personne, "
               "tendre ou amusante, 90 caracteres maximum\"}")
    texte, modele = appeler_avec_repli(cle, modeles, systeme, message)
    if not texte:
        return False
    m = re.search(r"\{.*\}", texte, re.S)
    try:
        choix = json.loads(m.group(0)) if m else {}
        n = int(choix.get("n", -1))
    except (ValueError, TypeError):
        return False
    if not 0 <= n < len(lignes):
        return False
    habitant, qui, phrase = lignes[n]
    extrait = " ".join(str(choix.get("extrait", "")).split()).strip(" «»\"")
    if not extrait or normaliser(extrait) not in normaliser(phrase):
        extrait = phrase  # l'IA a reformule : on garde la vraie phrase
    if len(extrait) > 200:
        extrait = extrait[:200].rsplit(" ", 1)[0] + "..."
    legende = " ".join(re.sub(r"[\[{][^\]}]*[\]}]", "", str(choix.get("legende", ""))).split())[:120]
    photo = {"jour": jour, "date": f"{nom_jour(monde['jour_semaine'])} {date_texte(monde['mois'], monde['jour'])}",
             "habitant": habitant, "qui": qui, "citation": extrait, "legende": legende, "nb": len(lignes),
             "heure": T(f"{monde['heure']}h", f"{monde['heure']}:00")}
    if derniere:
        pages[-1] = photo
    else:
        pages.append(photo)
    del pages[:-ALBUM_MAX]
    sauver_memoire(mem)
    log(f"Album ({photo['date']}, {modele}) : {joueur if qui == 'joueur' else habitant} : « {extrait} » - {legende}")
    return True


# ---------------------------------------------------------------------------------------------
# Mode economie (config "economie", 1 par defaut) : quand Gemini sature (quota de la minute ou
# plusieurs echecs d'affilee), le cerveau ne laisse plus l'habitant « dans la lune » :
#  - une question recoit une replique de reserve, ecrite a l'avance dans la voix de l'habitant
#    (reactions et relances qui vont avec tout) ;
#  - une ouverture qui ne peut pas etre generee reprend une ancienne ouverture deja dite.
# Une panne isolee garde la regle habituelle : « dans la lune » puis question renvoyee toute seule.
# ---------------------------------------------------------------------------------------------
ECHECS_D_AFFILEE = [0]
ECHECS_QUESTION = {}  # habitant -> (question, nombre d'echecs)
SECOURS_GENERIQUES = [
    "[surprise] Oh, vraiment, {joueur} ? | [idee] Ça me donne à réfléchir, {tic}. Raconte-moi un peu plus !",
    "[rire] Hi hi, tu as le don de me surprendre, {tic}. | [neutre] Et toi, ça va, ta journée ?",
    "[neutre] Hmm... je vois ce que tu veux dire, {joueur}. | [idee] Tu en penses quoi, toi, au fond ?",
    "[joie] C'est toujours agréable de discuter avec toi, {tic}. | [neutre] Qu'est-ce que tu as fait de beau aujourd'hui ?",
]


SECOURS_ANGLAIS = [
    "[surprise] Oh, really, {joueur}? | [idee] That gives me something to think about, {tic}. Tell me a little more!",
    "[rire] Hee hee, you always manage to surprise me, {tic}. | [neutre] So, how's your day going?",
    "[neutre] Hmm... I see what you mean, {joueur}. | [idee] What do you really think about it?",
    "[joie] It's always nice to chat with you, {tic}. | [neutre] What have you been up to today?",
]


def economie(cfg):
    return str(cfg.get("economie", "1")).strip() != "0"


def ia_saturee():
    return time.time() < QUOTA_PAUSE[0] or ECHECS_D_AFFILEE[0] >= 3


GENRES_SECOURS = {
    "mechant": "le joueur vient d'etre mechant ou vexant avec toi (tu es un peu blesse, sans etre mechant)",
    "triste": "le joueur dit qu'il ne va pas bien, qu'il est triste ou fatigue (tu le reconfortes)",
    "compliment": "le joueur vient de te faire un compliment ou de dire qu'il t'aime bien (tu es touche)",
    "merci": "le joueur te remercie",
    "salut": "le joueur te dit simplement bonjour",
    "question": "le joueur te pose une question precise que tu n'as pas bien saisie : tu reponds avec "
                "franchise que tu dois y reflechir ou que tu n'es pas sur, puis tu lui renvoies la question",
    "autre": "le joueur te raconte quelque chose : tu reagis avec interet et tu relances",
}


def genre_question(question):
    q = " " + normaliser(question) + " "
    def a(*mots):
        return any(re.search(r"\b" + m + r"\b", q) for m in mots)
    if anglais():
        if a("idiot", "stupid", "dumb", "ugly", "hate you", "shut up", "go away", "mean", "annoying", "loser", "jerk", "boring"):
            return "mechant"
        if a("sad", "not (feeling )?(well|good|great)", "tired", "sick", "ill", "depressed", "lonely", "crying", "exhausted"):
            return "triste"
        if a("pretty", "beautiful", "handsome", "cute", "lovely", "sweet", "kind", "adorable", "amazing", "awesome", "great",
             "love you", "like you", "best friend", "well done", "congrats", "congratulations"):
            return "compliment"
        if a("thanks", "thank you", "thx"):
            return "merci"
        if a("hi", "hello", "hey", "good (morning|evening|afternoon)", "howdy", "yo") and len(q.split()) <= 4:
            return "salut"
        if "?" in q or re.match(r"\s*(who|what|when|where|why|how|which|do|does|did|are|is|can|could|would|will|have) ", q):
            return "question"
        return "autre"
    if a("idiot", "idiote", "nul", "nulle", "moche", "bete", "deteste", "tais toi", "tais-toi", "degage", "pas sympa",
         "mechant", "mechante", "stupide", "laid", "laide", "agacant", "agacante", "enerves?"):
        return "mechant"
    if a("triste", "pas bien", "pas la forme", "fatigue", "fatiguee", "malade", "deprime", "seul", "seule", "pleure"):
        return "triste"
    if a("jolie?", "belle", "beau", "gentil", "gentille", "adorable", "mignon", "mignonne", "je t'aime", "t'adore",
         "super", "genial", "geniale", "bravo", "top", "aime bien", "trop bien"):
        return "compliment"
    if a("merci"):
        return "merci"
    if a("salut", "bonjour", "coucou", "hello", "bonsoir", "yo", "hey") and len(q.split()) <= 4:
        return "salut"
    if "?" in q or re.match(r"\s*(qui|quoi|que|qu'|comment|pourquoi|ou|quand|combien|quel|quelle|quels|quelles|"
                             r"est-ce|est ce|tu |as-tu|es-tu|aimes-tu|sais-tu)", q):
        return "question"
    return "autre"


def reponse_deja_donnee(mem, habitant, question, joueur):
    """Si le joueur a deja pose (presque) la meme chose a cet habitant, sa vraie reponse d'alors."""
    import difflib
    cible = normaliser(question)
    if len(cible) < 8:
        return None
    meilleure, score = None, 0.0
    lignes = mem["repliques"]
    for i, r in enumerate(lignes[:-1]):
        if r.get("qui") != "joueur" or r.get("habitant", "Kiki") != habitant or (joueur and r.get("joueur") != joueur):
            continue
        suite = lignes[i + 1]
        if suite.get("qui") != "habitant" or suite.get("habitant", "Kiki") != habitant:
            continue
        ratio = difflib.SequenceMatcher(None, cible, normaliser(r.get("texte", ""))).ratio()
        if ratio > score:
            meilleure, score = suite.get("texte"), ratio
    return meilleure if score >= 0.82 else None


def reponse_de_secours(mem, habitant, question="", joueur=""):
    """Reponse sans Gemini : d'abord la vraie reponse deja donnee a la meme question, sinon une replique
    de reserve qui correspond au genre de message (question, compliment, salut, tristesse...)."""
    deja = reponse_deja_donnee(mem, habitant, question, joueur) if question else None
    if deja:
        log(f"Mode economie : meme question deja posee a {habitant}, on reprend sa reponse d'alors")
        return nettoyer(re.sub(r"\{[^}]*\}", "", deja.replace("{joueur}", "\x00").replace("{tic}", "\x01"))
                        .replace("\x00", "{joueur}").replace("\x01", "{tic}"))
    genre = genre_question(question) if question else "autre"
    res = mem.get("reserve", {}).get(habitant, {})
    if isinstance(res, dict) and res.get("langue", "fr") != langue():
        res = {}
    par_genre = res.get("genres", {}) if isinstance(res, dict) else {}
    stock = par_genre.get(genre) or par_genre.get("autre") or T(SECOURS_GENERIQUES, SECOURS_ANGLAIS)
    servies = mem.setdefault("reserve_servies", {}).setdefault(habitant, [])
    libres = [t for t in stock if t not in servies] or stock
    texte = random.choice(libres)
    servies.append(texte)
    del servies[:-12]
    log(f"Mode economie : message du joueur classe « {genre} »")
    return nettoyer(texte)


def ouverture_recyclee(mem, habitant):
    """Une ancienne ouverture de cet habitant (dite il y a 1 a 30 jours), pas reprise recemment."""
    maintenant = datetime.datetime.now()
    precedente = None
    choix = []
    for r in mem["repliques"]:
        if r.get("habitant", "Kiki") != habitant:
            continue
        if r.get("qui") == "habitant" and (precedente is None or precedente.get("qui") != "joueur"):
            try:
                age = (maintenant - datetime.datetime.fromisoformat(r.get("date", ""))).days
            except ValueError:
                age = -1
            if 1 <= age <= 30 and r.get("langue", "fr") == langue() and len(r.get("texte", "")) > 20:
                choix.append(r["texte"])
        precedente = r
    deja = mem.setdefault("ouvertures_reprises", [])
    choix = [t for t in choix if t not in deja]
    if not choix:
        return None
    texte = random.choice(choix)
    deja.append(texte)
    del deja[:-50]
    return texte


def preparer_reserve(cle, modeles, cfg, mem):
    """Ecrit (1 appel) la reserve d'un habitant : 3 repliques par genre de message du joueur.
    Refaite tous les 3 jours."""
    reserve = mem.setdefault("reserve", {})
    ctx = lire_cles_valeurs(CONTEXTE)
    for habitant in habitants(cfg):
        r = reserve.get(habitant)
        if isinstance(r, dict) and r.get("genres") and time.time() - r.get("depuis", 0) < 3 * 86400 \
                and r.get("langue", "fr") == langue():
            continue
        systeme = (f"Tu es {habitant}, un habitant d'Animal Crossing. {fiche_de(habitant, ctx)}\n"
                   "Tu reponds uniquement par un objet JSON, sans markdown.")
        genres = "\n".join(f'- "{g}" : {d}' for g, d in GENRES_SECOURS.items())
        message = ("Prepare des repliques de secours, a dire quand tu n'as pas bien entendu le detail de ce que le "
                   "joueur dit, mais que tu sais de quel genre de message il s'agit :\n" + genres + "\n\n"
                   "Pour chaque genre, 3 repliques dans ta voix : 1 ou 2 bulles separees par \" | \", 150 caracteres "
                   "maximum, une etiquette d'emotion au debut de chaque bulle parmi [joie] [rire] [surprise] [neutre] "
                   "[idee] [triste] [gene], {joueur} pour le nom du joueur, {tic} pour ton tic (une fois sur trois). "
                   "Ne pretends jamais repondre a une question precise ni affirmer un fait precis ; pas de rendez-vous. "
                   'Format : {"question": ["...", "...", "..."], "compliment": [...], ...} avec tous les genres.')
        texte, modele = appeler_avec_repli(cle, modeles, systeme, message)
        if not texte:
            return False
        m = re.search(r"\{.*\}", texte, re.S)
        try:
            brut = json.loads(m.group(0)) if m else {}
        except ValueError:
            brut = {}
        par_genre = {}
        for g in GENRES_SECOURS:
            liste = brut.get(g) if isinstance(brut, dict) else None
            if isinstance(liste, list):
                liste = [nettoyer(str(t)) for t in liste if isinstance(t, str) and 10 < len(t) < 300]
                if liste:
                    par_genre[g] = liste
        if len(par_genre) < 4 or "question" not in par_genre:
            log(f"Mode economie : reserve de {habitant} illisible, nouvel essai plus tard")
            return False
        reserve[habitant] = {"genres": par_genre, "depuis": time.time(), "langue": langue()}
        sauver_memoire(mem)
        log(f"Mode economie : reserve prete pour {habitant} ({sum(map(len, par_genre.values()))} repliques, {modele})")
        return True
    return False


class EchecGeneration(Exception):
    pass


OPTIONS = os.path.join(ICI, "options.txt")  # ecrit par le jeu (menu Mods) : humeur, rumeurs, actions


def option(nom, defaut="1"):
    """Options du mode IA reglees dans le menu Mods du jeu (activees par defaut, sauf amour_pousse)."""
    if nom == "amour_pousse":
        defaut = "0"
    return lire_cles_valeurs(OPTIONS).get(nom, defaut) != "0"


# ---------------------------------------------------------------------------------------------
# Amour. Option "amour" (discret) : au-dessus de 70 d'amitie, certains habitants ont le beguin pour
# le joueur (timides, compliments, lettres tendres) sans le dire. Option "amour_pousse" : declaration,
# couple officiel, jalousie des autres et rumeurs. Tout reste mignon (jeu tout public).
MARIAGE_TAG = re.compile(r"\{\s*mariage\s*:\s*(oui|non|yes|no)\s*\}", re.IGNORECASE)
COUPLE_TAG = re.compile(r"\{\s*couple\s*:\s*(oui|non|yes|no)\s*\}", re.IGNORECASE)
TROIS_JOURS = 3 * 24 * 3600


def sans_accents(texte):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte or "") if unicodedata.category(c) != "Mn")


def ton_selon_amitie(a):
    """Facon de parler au joueur selon le palier d'amitie (meme seuils que le jeu)."""
    if a is None:
        return "Tu ne le connais pas encore : sois poli(e) et curieux(se), presente-toi un peu."
    if a < -30:
        return ("Tu es tres fache(e) contre lui : tu lui parles tres mal, tu es cassant(e), sarcastique et "
                "meprisant(e), tu le rembarres et tu abreges la conversation. Pas de grossierete ni d'insulte "
                "grave (jeu tout public), mais on doit sentir que tu lui en veux vraiment.")
    if a < 0:
        return ("Tu es fache(e) contre lui : tu es froid(e), sec(che), boudeur(se) et un peu piquant(e), tu "
                "reponds du bout des levres et tu lui fais sentir qu'il t'a decu(e). Pas de grossierete.")
    if a < 50:
        return "Vous vous entendez bien : parle-lui normalement, avec gentillesse et naturel, sans confidences intimes."
    if a < 70:
        return ("C'est ton meilleur ami : tu es tres complice, tu lui fais des confidences (tes secrets, tes doutes, "
                "tes petits projets, ce que tu penses vraiment des voisins), tu le taquines affectueusement et "
                "tu lui demandes conseil.")
    return ("Tu as des sentiments tres forts pour lui : il compte enormement pour toi, tu es tendre, attentionne(e), "
            "un peu emu(e) quand tu lui parles, et tu lui fais tes confidences les plus intimes.")


def amitie_de(ctx, habitant):
    m = re.search(r"\((-?\d+)\)", ctx.get("amitie_joueur_" + slug(habitant), "") or "")
    return int(m.group(1)) if m else None


def amour_de(mem, joueur, habitant):
    return mem.get("amour", {}).get(joueur, {}).get(habitant)


def en_couple_avec(mem, joueur):
    for h, st in mem.get("amour", {}).get(joueur, {}).items():
        if st.get("etat") in ("couple", "demande", "maries"):
            return h
    return None


GENRE_PERSO = {"normale": "fille", "chipie": "fille", "snob": "fille",
               "paresseux": "garcon", "sportif": "garcon", "grincheux": "garcon"}


def genre_de(ctx, habitant):
    return GENRE_PERSO.get(ctx.get("perso_" + slug(habitant), "") or perso_jeu(habitant), "")


def attirance_de(habitant, genre):
    """Orientation propre a chaque habitant, fixee une fois pour toutes : la plupart preferent l'autre
    genre, certains le meme, d'autres les deux. Renvoie l'ensemble des genres qui lui plaisent."""
    n = zlib.crc32(f"orientation-{habitant}".encode()) % 100
    autre = "garcon" if genre == "fille" else "fille"
    if n < 70:
        return {autre}
    if n < 85:
        return {genre} if genre else {autre}
    return {"fille", "garcon"}


def compatibles(ctx, habitant):
    """Le joueur et cet habitant peuvent-ils se plaire mutuellement ?"""
    g_h = genre_de(ctx, habitant)
    g_j = ctx.get("genre_joueur", "")
    if not g_h or not g_j:
        return True
    attire = lire_cles_valeurs(OPTIONS).get("attirance", "autre")
    if attire == "autre":  # par defaut : l'autre genre que celui du personnage
        attire = "garcons" if g_j == "fille" else "filles"
    plait_au_joueur = attire == "les-deux" or (attire == "filles" and g_h == "fille") or (attire == "garcons" and g_h == "garcon")
    return plait_au_joueur and g_j in attirance_de(habitant, g_h)


def maj_amour(mem, ctx, habitant, joueur):
    """Fait evoluer l'etat amoureux de cet habitant envers ce joueur ; renvoie l'etat (ou None)."""
    if not option("amour") or not joueur:
        return None
    a = amitie_de(ctx, habitant)
    if a is None:
        return None
    tous = mem.setdefault("amour", {}).setdefault(joueur, {})
    st = tous.get(habitant)
    echanges = sum(1 for r in mem["repliques"]
                   if r.get("habitant") == habitant and r.get("joueur") == joueur and r.get("qui") == "joueur")
    maintenant = time.time()
    change = False
    if st is None:
        # Palier "sentiment" (70 et plus) : s'il peut etre attire par le joueur, il tombe sous le charme.
        if a >= 70 and echanges >= 8 and compatibles(ctx, habitant):
            st = tous[habitant] = {"etat": "beguin", "depuis": maintenant}
            log(f"Amour : {habitant} a le beguin pour {joueur}")
            change = True
    else:
        etat = st.get("etat")
        if etat in ("beguin", "declare") and a < 50:
            del tous[habitant]
            log(f"Amour : le beguin de {habitant} pour {joueur} est passe")
            st, change = None, True
        elif etat == "couple" and a < 30:
            st.update({"etat": "separes", "depuis": maintenant})
            changer_humeur(mem, habitant, "triste", T(f"rupture avec {joueur}", f"breakup with {joueur}"))
            if option("rumeurs"):
                nouvelle_rumeur(mem, T(f"{habitant} et {joueur} se sont separes...", f"{habitant} and {joueur} broke up..."), habitant, T("son coeur brise", "a broken heart"), "amour")
            log(f"Amour : {habitant} et {joueur} se separent")
            change = True
        elif etat in ("repousse", "separes") and maintenant - st.get("depuis", 0) > TROIS_JOURS and a >= 70:
            st.update({"etat": "beguin", "depuis": maintenant})
            change = True
        elif etat in ("maries", "demande") and a < 30:
            st.update({"etat": "separes", "depuis": maintenant})
            changer_humeur(mem, habitant, "triste", T(f"separation d'avec {joueur}", f"separation from {joueur}"))
            if option("rumeurs"):
                nouvelle_rumeur(mem, T(f"{habitant} et {joueur} se sont separes apres leur mariage...", f"{habitant} and {joueur} split up after their wedding..."), habitant,
                                T("son coeur brise", "a broken heart"), "amour")
            log(f"Amour : {habitant} et {joueur} se separent")
            change = True
        elif (etat == "couple" and option("amour_pousse") and a >= 90 and echanges >= 25
              and maintenant - st.get("depuis", 0) > 24 * 3600 and maintenant > st.get("pas_avant", 0)):
            st["a_demander"] = True
        elif (etat == "beguin" and option("amour_pousse") and a >= 85 and echanges >= 15
              and not en_couple_avec(mem, joueur) and maintenant - st.get("depuis", 0) > 3600):
            st["a_declarer"] = True
    if change:
        sauver_memoire(mem)
    return st


def contexte_amour(mem, ctx, habitant, joueur, question):
    """Lignes de prompt sur les sentiments de cet habitant (et sur le couple du joueur)."""
    if not option("amour") or not joueur:
        return []
    lignes = []
    st = maj_amour(mem, ctx, habitant, joueur)
    etat = st.get("etat") if st else None
    pousse = option("amour_pousse")
    mignon = " Reste mignon, pudique et tout public (pas de contenu adulte)."
    a = amitie_de(ctx, habitant)
    if etat is None and a is not None and a >= 70 and not compatibles(ctx, habitant):
        lignes.append(f"{joueur} ne t'attire pas de cette facon : tu l'adores comme un ami tres cher, sans amour "
                      "romantique (pas de rougissements ni de mots doux).")
    if etat == "beguin":
        lignes.append(f"Tu as secretement le beguin pour {joueur} : tu es un peu timide et maladroit(e) avec lui, "
                      "tu rougis parfois (etiquettes [gene] ou [amour]), tu lui fais des compliments, mais tu ne lui "
                      "avoues pas." + mignon)
        if pousse and question is None and st.get("a_declarer"):
            lignes.append("Aujourd'hui, tu prends ton courage a deux mains : avoue-lui timidement que tu as le beguin "
                          f"pour lui et demande-lui s'il voudrait bien etre ton amoureux." + mignon)
            st.pop("a_declarer", None)
            st.update({"etat": "declare", "depuis": time.time()})
            sauver_memoire(mem)
            log(f"Amour : {habitant} va se declarer a {joueur}")
    elif etat == "declare":
        lignes.append(f"Tu as avoue ton beguin a {joueur} et tu attends sa reponse, le coeur battant." + mignon)
        if question is not None:
            lignes.append("S'il accepte d'etre ton amoureux, rejouis-toi et ajoute {couple:oui} au debut de ta "
                          "reponse ; s'il refuse clairement, sois triste mais digne et ajoute {couple:non}. "
                          "S'il ne repond pas encore clairement, n'ajoute rien.")
    elif etat == "couple":
        lignes.append(f"Tu es en couple avec {joueur} (vous etes amoureux, tout le village le sait) : tu es tendre, "
                      "tu lui donnes parfois un petit surnom affectueux et tu es heureux(se) de le voir." + mignon)
        if pousse and question is None and st.get("a_demander"):
            lignes.append("Aujourd'hui, tu as prepare ce moment depuis longtemps : fais-lui ta DEMANDE EN MARIAGE, "
                          "avec emotion, maladresse et beaucoup de tendresse, et demande-lui s'il veut bien t'epouser."
                          + mignon)
            st.pop("a_demander", None)
            st.update({"etat": "demande", "depuis_couple": st.get("depuis"), "depuis": time.time()})
            sauver_memoire(mem)
            log(f"Amour : {habitant} va demander {joueur} en mariage")
        elif pousse and question is not None:
            lignes.append("Si le joueur te demande en mariage : si votre amitie est de 80 ou plus, accepte avec une "
                          "immense joie et ajoute {mariage:oui} au debut ; sinon dis-lui tendrement que c'est un "
                          "peu tot et ajoute {mariage:non}.")
    elif etat == "demande":
        lignes.append(f"Tu viens de demander {joueur} en mariage et tu attends sa reponse, le coeur battant." + mignon)
        if question is not None:
            lignes.append("S'il accepte de t'epouser, explose de joie et ajoute {mariage:oui} au debut ; s'il refuse "
                          "ou veut attendre, sois triste mais comprehensif(ve) et ajoute {mariage:non}. S'il ne "
                          "repond pas encore clairement, n'ajoute rien.")
    elif etat == "maries":
        jour = datetime.datetime.fromtimestamp(st.get("mariage", time.time()))
        lignes.append(f"Tu es marie(e) avec {joueur} depuis le {jour.strftime('%d/%m/%Y')} : tu es son epoux(se), "
                      "tendre et complice, tu l'appelles parfois par un petit surnom, tu parles de vos souvenirs et "
                      "de vos projets a deux au village (dans le jeu, vous gardez chacun votre maison)." + mignon)
        aujourd_hui = datetime.date.today()
        if aujourd_hui.day == jour.day and aujourd_hui != jour.date():
            mois = (aujourd_hui.year - jour.year) * 12 + aujourd_hui.month - jour.month
            quoi = f"{mois // 12} an(s)" if mois % 12 == 0 else f"{mois} mois"
            lignes.append(f"Aujourd'hui, c'est votre anniversaire de mariage ({quoi}) ! Fete-le avec lui, "
                          "rappelle un souvenir de votre mariage.")
    elif etat == "repousse":
        lignes.append(f"{joueur} a refuse ta declaration : tu es encore un peu gene(e) avec lui, mais tu restes "
                      "son ami(e). N'en reparle pas sauf s'il le fait.")
    elif etat == "separes":
        lignes.append(f"{joueur} et toi avez ete en couple, mais c'est fini : tu as un pincement au coeur en lui "
                      "parlant. Reste digne.")
    g_j = ctx.get("genre_joueur", "")
    if g_j:
        lignes.append(f"Le joueur est un{'e fille' if g_j == 'fille' else ' garcon'} : accorde bien les mots qui le concernent.")
    if pousse and question is not None and etat not in ("couple", "declare", "demande", "maries"):
        if etat == "beguin" or (compatibles(ctx, habitant) and (amitie_de(ctx, habitant) or 0) >= 70):
            lignes.append("Si le joueur te declare son amour ou te demande d'etre son amoureux(se) : accepte avec "
                          "emotion et ajoute {couple:oui} au debut.")
        else:
            lignes.append("Si le joueur te declare son amour ou te demande d'etre son amoureux(se) : refuse "
                          "gentiment (tu tiens a lui comme ami, " + ("tu n'es pas attire(e) par lui de cette facon"
                          if not compatibles(ctx, habitant) else "c'est trop tot") + ") et ajoute {couple:non}.")
    elif not pousse and question is not None:
        lignes.append("Si le joueur te fait une declaration d'amour, reagis avec gene et tendresse, sans t'engager.")
    if pousse and couple_village_de(mem, habitant):
        lignes.append(f"Tu es en couple avec {couple_village_de(mem, habitant)}, un habitant du village : tu peux en "
                      "parler avec tendresse (tout public).")
    if pousse:
        autre = en_couple_avec(mem, joueur)
        if autre and autre != habitant:
            marie = (amour_de(mem, joueur, autre) or {}).get("etat") == "maries"
            l = (f"{joueur} est marie(e) avec {autre}" if marie else f"{joueur} est en couple avec {autre}") + \
                " (tout le village le sait, tu peux en parler)."
            if etat == "beguin":
                l += " Tu en es un peu jaloux(se) : laisse-le paraitre gentiment."
            lignes.append(l)
    return lignes


def couple_village_de(mem, habitant):
    for c in mem.get("couples_village", []):
        if habitant in c:
            return c[0] if c[1] == habitant else c[1]
    return None


def peuvent_s_aimer(ctx, a, b):
    ga, gb = genre_de(ctx, a), genre_de(ctx, b)
    return bool(ga and gb) and gb in attirance_de(a, ga) and ga in attirance_de(b, gb)


def reponse_mariage(mem, cfg, habitant, joueur, oui):
    """Tag {mariage:oui/non} : le grand jour (mode amour pousse)."""
    if not option("amour") or not option("amour_pousse") or not joueur:
        return
    tous = mem.setdefault("amour", {}).setdefault(joueur, {})
    st = tous.get(habitant)
    if not st or st.get("etat") not in ("couple", "demande"):
        return
    if oui:
        st.update({"etat": "maries", "depuis": time.time(), "mariage": time.time()})
        log(f"Amour : {habitant} et {joueur} se marient !")
        changer_humeur(mem, habitant, "ravi", T(f"vient d'epouser {joueur}", f"just married {joueur}"))
        if option("rumeurs"):
            r = nouvelle_rumeur(mem, T(f"{habitant} et {joueur} se sont maries ! Tout le village en parle.", f"{habitant} and {joueur} got married! The whole village is talking about it."), habitant,
                                T("son coeur", "their heart"), "amour")
            if r:
                for h in habitants(cfg):
                    if h != habitant:
                        r["connue_par"][h] = {"version": r["texte"], "de": habitant, "croit": True,
                                              "quand": datetime.datetime.now().isoformat(timespec="minutes")}
        for h in habitants(cfg):
            if h == habitant:
                continue
            autre = tous.get(h)
            if autre and autre.get("etat") in ("beguin", "declare"):
                changer_humeur(mem, h, "triste", T(f"{joueur} a epouse {habitant}", f"{joueur} married {habitant}"), faible=True)
            else:
                changer_humeur(mem, h, "joyeux", T(f"le mariage de {habitant} et {joueur}", f"the wedding of {habitant} and {joueur}"), faible=True)
        # Cadeau de mariage par la poste, avec une lettre.
        promettre_cadeau(mem, cfg, habitant, joueur, "meuble",
                         f"Pour fêter notre mariage, je t'envoie un cadeau souvenir de ce grand jour !",
                         "On se marie !")
        mem.setdefault("mariages", []).append({"habitant": habitant, "joueur": joueur,
                                                "date": datetime.datetime.now().isoformat(timespec="minutes")})
    else:
        if st.get("etat") == "demande":
            st.update({"etat": "couple", "depuis": st.get("depuis_couple", time.time()),
                       "pas_avant": time.time() + 2 * 24 * 3600})
            changer_humeur(mem, habitant, "triste", T(f"{joueur} n'est pas pret pour le mariage", f"{joueur} isn't ready for marriage"))
            log(f"Amour : {joueur} a refuse la demande en mariage de {habitant}")
    sauver_memoire(mem)


def reponse_couple(mem, habitant, joueur, oui):
    """Tag {couple:oui/non} dans une reponse (mode amour pousse)."""
    if not option("amour") or not option("amour_pousse") or not joueur:
        return
    tous = mem.setdefault("amour", {}).setdefault(joueur, {})
    st = tous.get(habitant)
    if oui:
        ancien = en_couple_avec(mem, joueur)
        if ancien and ancien != habitant:
            tous[ancien].update({"etat": "separes", "depuis": time.time()})
            changer_humeur(mem, ancien, "triste", T(f"{joueur} l'a quitte pour {habitant}", f"{joueur} left for {habitant}"))
        tous[habitant] = {"etat": "couple", "depuis": time.time()}
        changer_humeur(mem, habitant, "ravi", T(f"en couple avec {joueur}", f"in love with {joueur}"))
        log(f"Amour : {habitant} et {joueur} sont en couple !")
        if option("rumeurs"):
            nouvelle_rumeur(mem, T(f"{habitant} et {joueur} sont en couple !", f"{habitant} and {joueur} are a couple!"), habitant, T("son coeur", "their heart"), "amour")
        for h, autre in tous.items():
            if h != habitant and autre.get("etat") in ("beguin", "declare"):
                changer_humeur(mem, h, "triste", T(f"jaloux : {joueur} est en couple avec {habitant}", f"jealous: {joueur} is with {habitant}"))
    elif st and st.get("etat") == "declare":
        st.update({"etat": "repousse", "depuis": time.time()})
        changer_humeur(mem, habitant, "triste", T(f"{joueur} a refuse sa declaration", f"{joueur} turned down the confession"))
        log(f"Amour : {joueur} a refuse la declaration de {habitant}")
    sauver_memoire(mem)


# ---------------------------------------------------------------------------------------------
# Rumeurs : nees d'une rencontre, d'une action du joueur ou de ce qu'il raconte, elles passent
# d'un voisin a l'autre lors des rencontres et se deforment un peu a chaque fois.
RUMEUR_TAG = re.compile(r"\{\s*rumeur\s*:\s*([^}]*)\}", re.IGNORECASE)
CROIT_TAG = re.compile(r"\{\s*croit\s*:\s*(oui|non|yes|no)\s*\}", re.IGNORECASE)


def nouvelle_rumeur(mem, texte, connue_par, source, origine):
    texte = " ".join((texte or "").split())[:200]
    if not texte:
        return None
    rumeurs = mem.setdefault("rumeurs", [])
    r = {"id": int(time.time() * 1000) % 10**9, "texte": texte, "origine": origine,
         "nee": datetime.datetime.now().isoformat(timespec="minutes"),
         "connue_par": {connue_par: {"version": texte, "de": source, "croit": True,
                                     "quand": datetime.datetime.now().isoformat(timespec="minutes")}}}
    rumeurs.append(r)
    del rumeurs[:-25]
    sauver_memoire(mem)
    log(f"Rumeur nee ({origine}) chez {connue_par} : {texte}")
    return r


def rumeurs_de(mem, habitant, n=3):
    """Les dernieres rumeurs que connait cet habitant : [(rumeur, sa version)]."""
    out = [(r, r["connue_par"][habitant]) for r in mem.get("rumeurs", []) if habitant in r.get("connue_par", {})]
    return out[-n:]


def rumeur_a_transmettre(mem, a, b):
    """Une rumeur que a connait et pas b (la plus recente)."""
    for r in reversed(mem.get("rumeurs", [])):
        cp = r.get("connue_par", {})
        if a in cp and b not in cp:
            return r
    return None


def jeu_actif():
    """Economie d'appels : le travail de fond (repliques, rencontres, livre) seulement pendant une partie."""
    try:
        return time.time() - os.path.getmtime(EN_JEU) < 120
    except OSError:
        return False


ESPACEMENT_FOND = 4  # secondes minimum entre deux appels de fond (laisse de la marge aux questions)
DERNIER_FOND = [0.0]
QUOTA_PAUSE = [0.0]  # apres un 429 : pas d'appel de fond avant cette heure


def attendre_fond():
    """Espace les appels de fond ; renvoie False si une question du joueur arrive entre-temps."""
    while time.time() - DERNIER_FOND[0] < ESPACEMENT_FOND or time.time() < QUOTA_PAUSE[0]:
        if question_en_attente():
            return False
        time.sleep(0.1)
    DERNIER_FOND[0] = time.time()
    return True


def question_en_attente():
    try:
        return any(n.startswith("question-") and n.endswith(".txt") for n in os.listdir(ICI))
    except OSError:
        return False


def traiter_habitant(cle, modeles, cfg, mem, habitant, fond=True):
    """Une passe pour un habitant : memorise la replique dite, repond a une question, prepare la suivante."""
    lue, question_f, reponse_f, replique_f = (fichier(b, habitant) for b in ("replique-lue", "question", "reponse", "replique"))
    if os.path.exists(lue):  # le jeu a utilise une replique : on la memorise
        with open(lue, encoding="utf-8-sig") as f:
            dite = f.read().strip()
        ctx = lire_cles_valeurs(CONTEXTE)
        mem["repliques"].append({
            "date": datetime.datetime.now().isoformat(timespec="minutes"),
            "habitant": habitant,
            "qui": "habitant",
            "joueur": ctx.get("joueur", ""),
            "texte": dite,
            **({"langue": "en"} if anglais() else {}),
        })
        quete_dite(mem, habitant, ctx.get("joueur", ""))
        sauver_memoire(mem)
        os.remove(lue)
        log(f"Replique de {habitant} dite en jeu, ajoutee a la memoire ({len(mem['repliques'])} au total)")
    quete_donnee(mem, cfg, habitant)
    fin_f = fichier("fin", habitant)
    if os.path.exists(fin_f):  # bouton "Au revoir" (ou Entree a vide) dans le jeu
        joueur_fin = ""
        try:
            with open(fin_f, encoding="utf-8-sig") as f:
                joueur_fin = f.read().strip()
        except OSError:
            pass
        os.remove(fin_f)
        cloturer(mem, habitant, joueur_fin or lire_cles_valeurs(CONTEXTE).get("joueur", ""))
        return True
    if os.path.exists(question_f):  # le joueur a ecrit quelque chose : on repond tout de suite
        with open(question_f, encoding="utf-8-sig") as f:
            question = f.read().strip()
        os.remove(question_f)
        ctx = lire_cles_valeurs(CONTEXTE)
        log(f"{ctx.get('joueur', 'Joueur')} a {habitant} : {question}")
        reponse = generer(cle, modeles, cfg, mem, question, habitant)
        if not reponse:
            ECHECS_QUESTION[habitant] = (question, ECHECS_QUESTION.get(habitant, ("", 0))[1] + 1
                                         if ECHECS_QUESTION.get(habitant, ("", 0))[0] == question else 1)
            if economie(cfg) and (ia_saturee() or ECHECS_QUESTION[habitant][1] >= 3):
                reponse = reponse_de_secours(mem, habitant, question, ctx.get("joueur", ""))
                log(f"Mode economie : Gemini sature, {habitant} repond avec une replique de reserve : {reponse}")
        else:
            ECHECS_QUESTION.pop(habitant, None)
        if not reponse:
            # IA surchargee : le jeu redemande au joueur, sa question deja remplie (rien en memoire).
            log(f"Pas de reponse pour {habitant} : le jeu va re-proposer la question")
            tmp = reponse_f + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write("{echec}")
            os.replace(tmp, reponse_f)
            return True
        m_mariage = MARIAGE_TAG.search(reponse)
        if m_mariage:
            reponse = MARIAGE_TAG.sub("", reponse).strip()
            reponse = re.sub(r"^\|\s*", "", reponse).strip()
            reponse_mariage(mem, cfg, habitant, ctx.get("joueur", ""), m_mariage.group(1).lower() in ("oui", "yes"))
        m_couple = COUPLE_TAG.search(reponse)
        if m_couple:
            reponse = COUPLE_TAG.sub("", reponse).strip()
            reponse = re.sub(r"^\|\s*", "", reponse).strip()
            reponse_couple(mem, habitant, ctx.get("joueur", ""), m_couple.group(1).lower() in ("oui", "yes"))
        a_avant = amitie_de(ctx, habitant)
        fache = a_avant is not None and a_avant < 0
        reponse, amitie = extraire_amitie(reponse, maxi=8 if fache and pardon_possible(mem, ctx.get("joueur", ""), habitant) else 3)
        if fache and amitie > 3:
            pardon_utilise(mem, ctx.get("joueur", ""), habitant)
            log(f"Reconciliation : {habitant} accepte des excuses de {ctx.get('joueur', '')} ({amitie:+d})")
        reponse, humeur, raison = extraire_humeur(reponse)
        m_rum = RUMEUR_TAG.search(reponse)
        if m_rum:
            reponse = RUMEUR_TAG.sub("", reponse).strip()
            reponse = re.sub(r"^\|\s*", "", reponse).strip()
            if option("rumeurs"):
                nouvelle_rumeur(mem, m_rum.group(1), habitant, ctx.get("joueur", "") or T("le joueur", "the player"), "joueur")
        joueur_ = ctx.get("joueur", "") or T("le joueur", "the player")
        if humeur:
            changer_humeur(mem, habitant, humeur, raison or T(f"a cause de ce que {joueur_} a dit", f"because of what {joueur_} said"))
        elif amitie >= 2:
            changer_humeur(mem, habitant, "ravi", T(f"{joueur_} a ete adorable", f"{joueur_} was adorable"))
        elif amitie <= -3:
            changer_humeur(mem, habitant, "en colère", T(f"{joueur_} a ete tres blessant", f"{joueur_} was very hurtful"))
        elif amitie <= -2:
            changer_humeur(mem, habitant, "vexé", T(f"{joueur_} a ete mechant", f"{joueur_} was mean"))
        reponse, liens = extraire_liens(reponse)
        m_quete = QUETE_TAG.search(reponse)
        if m_quete:
            reponse = QUETE_TAG.sub("", reponse).strip()
            reponse = re.sub(r"^\|\s*", "", reponse).strip()
            trouve = trouver_objet(m_quete.group(1))
            if trouve and ctx.get("joueur"):
                mem.setdefault("quetes", {}).setdefault(ctx["joueur"], {})
                lancer_quete(mem, ctx["joueur"], habitant, trouve[0], trouve[1])
        reponse, cadeau = extraire_cadeau(reponse)
        if cadeau:
            promettre_cadeau(mem, cfg, habitant, ctx.get("joueur", ""), cadeau, reponse, question)
        for nom, n in liens:
            ecrire_lien(habitant, nom, n, False)
            log(f"Ce que {ctx.get('joueur', 'le joueur')} a dit change l'avis de {habitant} sur {nom} : {n:+d}")
        if amitie:
            log(f"Effet sur l'amitie de {habitant} : {amitie:+d}")
        quand = datetime.datetime.now().isoformat(timespec="minutes")
        mem["repliques"].append({"date": quand, "habitant": habitant, "qui": "joueur", "joueur": ctx.get("joueur", ""), "texte": question})
        mem["repliques"].append({"date": quand, "habitant": habitant, "qui": "habitant", "joueur": ctx.get("joueur", ""), "texte": reponse})
        sauver_memoire(mem)
        tmp = reponse_f + ".tmp"
        au_revoir = dit_au_revoir(question)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{{amitie:{amitie}}} " + ("{fin} " if au_revoir else "") + reponse)
        os.replace(tmp, reponse_f)
        if au_revoir:
            cloturer(mem, habitant, ctx.get("joueur", ""))
        # la replique d'ouverture preparee ne tient plus compte de cette conversation
        if os.path.exists(replique_f):
            os.remove(replique_f)
        return True
    if not fond:
        return False
    # Replique preparee il y a trop longtemps (ex. "ce soir" lu le lendemain matin) : on la refait.
    if os.path.exists(replique_f) and time.time() - os.path.getmtime(replique_f) > PEREMPTION:
        os.remove(replique_f)
        log(f"Replique de {habitant} trop ancienne, on en prepare une plus fraiche")
    if not os.path.exists(replique_f):
        if not attendre_fond():
            return True  # une question est arrivee : on y repond d'abord
        texte = generer(cle, modeles, cfg, mem, None, habitant)
        if not texte and economie(cfg) and ia_saturee():
            texte = ouverture_recyclee(mem, habitant)
            if texte:
                log(f"Mode economie : Gemini sature, {habitant} reprend une ancienne ouverture : {texte}")
        if not texte:
            raise EchecGeneration()
        tmp = replique_f + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texte)
        os.replace(tmp, replique_f)
        return True
    return False



# ---------------------------------------------------------------------------------------------
# Visites : une fois par jour de jeu (config "visites", 0 = jamais), un habitant ami (amitie 30+, pas
# fache) vient attendre le joueur devant chez lui. Le cerveau ecrit visite.txt (joueur, habitant) et
# refait la replique d'ouverture de ce visiteur avec la raison de sa visite ; le jeu place l'habitant
# dans le bloc de la maison du joueur et, quand le joueur arrive, l'habitant vient lui parler
# (visite-faite.txt). Apres la discussion, il rentre chez lui.
# ---------------------------------------------------------------------------------------------
VISITE = os.path.join(ICI, "visite.txt")
VISITE_FAITE = os.path.join(ICI, "visite-faite.txt")
PROCHAIN_TIRAGE_VISITE = [time.time() + 120]
RAISONS_VISITE = [
    "tu avais une nouvelle du village a lui raconter",
    "tu voulais simplement prendre de ses nouvelles",
    "tu t'ennuyais et tu avais envie de le voir",
    "tu voulais lui demander un conseil sur quelque chose qui te tracasse",
    "tu passais dans le coin en te promenant et tu t'es dit que tu allais l'attendre",
    "tu voulais lui raconter ce que tu as fait aujourd'hui",
    "tu voulais lui proposer une idee (sans rendez-vous ni activite ensemble)",
]


def visite_de(mem, joueur):
    return mem.setdefault("visites", {}).get(joueur)


def visites(mem, cfg):
    """Decide (rarement) une visite et suit son etat."""
    try:
        par_jour = int(cfg.get("visites", "1") or 0)
    except ValueError:
        par_jour = 1
    # Mode essai : « visite_test = 2 » -> une visite certaine 2 minutes apres la precedente,
    # sans limite par jour ni horaire (0 = mode normal).
    try:
        essai = float(cfg.get("visite_test", "0") or 0)
    except ValueError:
        essai = 0
    ctx = lire_cles_valeurs(CONTEXTE)
    joueur = ctx.get("joueur", "")
    if not joueur:
        return
    v = visite_de(mem, joueur)
    # Le jeu signale que la visite a eu lieu.
    if os.path.exists(VISITE_FAITE):
        donnees = lire_cles_valeurs(VISITE_FAITE)
        os.remove(VISITE_FAITE)
        hab = donnees.get("habitant", "")
        jr = donnees.get("joueur", joueur)
        vv = visite_de(mem, jr)
        if vv and vv.get("habitant", "").lower() == hab.lower():
            vv.update({"etat": "faite", "faite": time.time()})
        mem.setdefault("visites_faites", {}).setdefault(jr, {})
        mem["visites_faites"][jr][hab] = mem["visites_faites"][jr].get(hab, 0) + 1
        mem["repliques"].append({"date": datetime.datetime.now().isoformat(timespec="minutes"), "habitant": hab,
                                 "qui": "habitant", "joueur": jr,
                                 "texte": T("(Je suis alle rendre visite a {joueur} : je l'ai attendu devant chez lui.)", "(I went to visit {joueur} and waited outside their house.)")})
        sauver_memoire(mem)
        log(f"Visite : {hab} est alle voir {jr} devant chez lui")
        return
    monde = lire_monde()
    jour = cle_jour(monde)
    # Visite tiree en mode essai pas encore partie alors que l'essai est fini : on l'annule
    # (sinon elle restait dans visite.txt et arrivait plus tard, meme sans l'amitie requise).
    if essai <= 0 and v and v.get("etat") == "prevue" and v.get("essai"):
        v["etat"] = "annulee"
        if os.path.exists(VISITE):
            os.remove(VISITE)
        sauver_memoire(mem)
        log(f"Visite d'essai de {v.get('habitant')} annulee (visite_test = 0)")
        return
    # Visite prevue jamais faite (joueur parti, habitant couche...) : abandonnee apres 3 h.
    if v and v.get("etat") == "prevue" and time.time() - v.get("depuis", 0) > 3 * 3600:
        v["etat"] = "ratee"
        for f in (VISITE, os.path.join(ICI, "visite-lue.txt")):
            if os.path.exists(f):
                os.remove(f)
        sauver_memoire(mem)
        log(f"Visite de {v.get('habitant')} abandonnee (le joueur n'est pas venu)")
        return
    if (par_jour <= 0 and essai <= 0) or os.path.exists(VISITE) or (v and v.get("etat") == "prevue"):
        return
    if essai > 0:
        derniere = max((v or {}).get("faite", 0), (v or {}).get("depuis", 0), DEBUT_VISITE_ESSAI[0])
        if time.time() - derniere < essai * 60:
            return
    elif not visite_tirage_ok(mem, joueur, monde, jour, par_jour):
        return
    candidats = []
    for h in habitants(cfg):
        a = amitie_de(ctx, h)
        # En essai, tout habitant pas fache suffit (poids minimum 1).
        if a is None or a < (0 if essai > 0 else 30):
            continue
        a = max(a, 1)
        if essai <= 0 and v and v.get("habitant") == h and v.get("jour") == jour:
            continue
        candidats.append((h, a))
    if not candidats:
        if essai > 0:
            log("Visite (essai) : aucun habitant qui ne soit pas fache")
            DEBUT_VISITE_ESSAI[0] = time.time()
        return
    return visite_lancer(mem, cfg, joueur, jour, v, candidats, essai > 0)


DEBUT_VISITE_ESSAI = [time.time()]


def visite_tirage_ok(mem, joueur, monde, jour, par_jour):
    faites_aujourdhui = sum(1 for x in mem.get("visites_jours", {}).get(joueur, []) if x == jour)
    if faites_aujourdhui >= par_jour or not (8 <= monde["heure"] < 20):
        return False
    # Un tirage toutes les 2 minutes (une chance sur 4) : la visite arrive un moment apres le debut
    # de la partie (une dizaine de minutes en moyenne), pas tout de suite.
    if time.time() < PROCHAIN_TIRAGE_VISITE[0]:
        return False
    PROCHAIN_TIRAGE_VISITE[0] = time.time() + 120
    return random.random() <= 0.25


def visite_lancer(mem, cfg, joueur, jour, v, candidats, essai=False):
    poids = [a for _, a in candidats]
    habitant = random.choices([h for h, _ in candidats], weights=poids)[0]
    raison = random.choice(RAISONS_VISITE)
    if (amour_de(mem, joueur, habitant) or {}).get("etat") in ("couple", "maries", "demande"):
        raison = "tu avais envie de lui faire la surprise de l'attendre devant chez lui"
    mem["visites"][joueur] = {"habitant": habitant, "jour": jour, "etat": "prevue", "raison": raison,
                              "depuis": time.time(), "essai": essai}
    mem.setdefault("visites_jours", {}).setdefault(joueur, [])
    mem["visites_jours"][joueur] = [x for x in mem["visites_jours"][joueur] if x == jour] + [jour]
    tmp = VISITE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(f"joueur = {joueur}\nhabitant = {habitant}\n")
    os.replace(tmp, VISITE)
    replique_f = fichier("replique", habitant)
    if os.path.exists(replique_f):  # l'ouverture preparee ne parle pas de la visite : on la refait
        os.remove(replique_f)
    sauver_memoire(mem)
    log(f"Visite : {habitant} va attendre {joueur} devant chez lui ({raison})")


def contexte_visite(mem, ctx, habitant, joueur, question):
    """Lignes de prompt pendant une visite."""
    v = visite_de(mem, joueur) if joueur else None
    if not v or v.get("habitant") != habitant:
        return []
    if v.get("etat") == "prevue" and question is None:
        return [f"IMPORTANT : tu es venu(e) expres jusque devant la maison de {joueur} pour lui rendre visite, parce que "
                f"{v.get('raison', 'tu avais envie de le voir')}. Tu l'attendais devant chez lui et tu vas a sa rencontre "
                "des qu'il sort. Commence par le saluer en disant que tu l'attendais (ou que tu passais le voir), puis "
                "explique pourquoi tu es venu(e) et lance la discussion avec une question ouverte. Ne propose pas d'aller "
                "quelque part ensemble."]
    if v.get("etat") == "faite" and question is not None and time.time() - v.get("faite", 0) < 3600:
        return [f"Tu es en visite devant la maison de {joueur} (tu es venu(e) le voir parce que "
                f"{v.get('raison', 'tu avais envie de le voir')})."]
    return []

if __name__ == "__main__":
    main()
