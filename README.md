# Nookery : version française et Living Village

[English summary](#english)

Deux mods pour [Nookery (ACGC-PC-Port)](https://github.com/flyngmt/ACGC-PC-Port), le port PC d'Animal Crossing (GameCube).

- **Version française** : dialogues, courrier, objets, menus et interface en français, à partir du disque européen.
- **Living Village** : les habitants discutent librement, en français ou en anglais, grâce à l'IA Google Gemini. Ils ont une mémoire,
  des humeurs, des liens entre eux, et envoient des lettres et des cadeaux.

**Aucun fichier du jeu n'est fourni.** Il faut ses propres disques. Projet non officiel, sans lien avec Nintendo ni Google.

## Ce qu'il faut

- Windows, Git, Python 3 et Visual Studio 2022 (C++), pour compiler Nookery.
- Les deux ISO ci-dessous, dans un dossier `rom` à créer ici.
- Pour Living Village seulement : une clé Gemini personnelle, à créer dans Google AI Studio.

| | Version USA (le jeu) | Version européenne (textes français) |
|---|---|---|
| Nom attendu | `Animal Crossing (USA, Canada).iso` | `Animal Crossing (Europe) (EnFrDeEsIt).iso` |
| Identifiant | GAFE01, révision 0 | GAFP01, révision 0 |
| Taille | 1 459 978 240 octets | 1 459 978 240 octets |
| CRC32 | `7be72542` | `37b56050` |
| MD5 | `7853049ccd0c1e2bffeb5b12393a5409` | `c5a4d1535655ddbc84a95c305fecda55` |
| SHA-1 | `2d2b1fa3883f49af779ce9ca133db3be17be8f32` | `e5358089343299de67cbc87d8868dfe07baac44f` |

Les formats compressés (RVZ, CISO...) ne sont pas lus. Les empreintes européennes sont celles du disque utilisé pour
créer cette version ; un autre disque peut donner un résultat incorrect.

## Installer

1. Dans ce dossier, récupérer la version de Nookery prévue et appliquer les mods :

   ```powershell
   git clone https://github.com/flyngmt/ACGC-PC-Port.git Nookery-src
   git -C Nookery-src checkout 79f870a30b2f
   git -C Nookery-src submodule update --init --recursive
   git -C Nookery-src apply --whitespace=nowarn ../modifications.patch
   ```

2. Compiler Nookery en suivant `Nookery-src/BUILDING.md`.
3. Fabriquer les textes français (ajouter `--genre f` si le personnage est une fille) :

   ```powershell
   python -I vf-tools/build_vf_data.py
   ```

4. Copier à côté de `Nookery.exe` le dossier `vf-data` obtenu et le dossier `living-village`.
5. Écrire sa clé Gemini dans `living-village\cle-gemini.txt`.

Chaque mod s'active ou se coupe dans le menu du jeu, onglet **Mods**. Le mode d'emploi complet de Living Village est
dans [living-village/README.md](living-village/README.md).

### Langue de l'écran d'accueil et des menus

Langue de l'écran d'accueil et des menus : bouton **Langue** de l'accueil, ou Paramètres > **Langue** (Automatique,
Français, English). « Automatique » suit la version française. Le changement est immédiat, sans relance.

### Living Village en anglais, sans la version française

L'ISO européenne et l'étape 3 sont inutiles. Dans l'onglet **Mods**, mettre **Langue des habitants** sur `English` et
désactiver **Version française**, de préférence avant de commencer un village.

## À savoir

- **Vie privée** : avec Living Village, les messages écrits aux habitants, le nom du joueur et des éléments de la partie
  sont envoyés à Google Gemini. Ne rien y écrire de confidentiel.
- **Clé Gemini** : ne jamais la partager ni la publier. Git ignore déjà ce fichier, ainsi que la mémoire des habitants.
- **Ne pas redistribuer `vf-data`** : il contient les textes officiels du jeu.
- Restent en anglais : l'audio et quelques textures.
- La modification change aussi le train en écran large et le logo de démarrage, et retire la recherche de mises à jour.

## Contenu

| Élément | Rôle |
|---|---|
| `modifications.patch` | la partie des deux mods intégrée à Nookery |
| `living-village` | le cerveau IA, ses réglages et deux fiches d'habitants |
| `vf-tools` | les scripts qui fabriquent `vf-data` à partir des ISO |
| `LICENSE-Nookery.txt` | la licence du projet d'origine (MIT, et CC0 pour la décompilation) |

La licence des mods eux-mêmes n'est pas encore choisie.

## English

Two mods for [Nookery (ACGC-PC-Port)](https://github.com/flyngmt/ACGC-PC-Port): an official-text French version, and
**Living Village**, where villagers chat freely through Google Gemini, with memory, moods, rumors, letters and gifts.
Living Village works in English or French.

**No game files are included.** To play Living Village in English:

1. You need Windows, Git, Python 3, Visual Studio 2022 (C++), your own USA disc image (GAFE01, revision 0) and your own
   Gemini key. The European disc is only needed for the French version.
2. Run the four `git` commands of step 1 above, then build Nookery with `Nookery-src/BUILDING.md`.
3. Copy the `living-village` folder next to `Nookery.exe` and write your key in `living-village\cle-gemini.txt`.
4. In the game menu, **Mods** tab, set **Villagers' language** to `English` and turn **French version** off, preferably
   before starting a town.
5. The launch screen and menus follow that choice; to set them yourself, use the **Language** button on the launch
   screen, or **Settings**.

Messages you write, your player name and parts of your game state are sent to Google Gemini. Never share your key.
The code comments, the settings file and the full manual are in French.
