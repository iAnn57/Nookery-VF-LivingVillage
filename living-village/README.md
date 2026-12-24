# Living Village : les habitants parlent avec l'IA

Living Village est un mod pour Nookery, le port PC d'Animal Crossing (GameCube).

Avec lui, les habitants du village discutent vraiment avec toi, en français :
- tu leur écris ce que tu veux et ils répondent ;
- ils ont une personnalité et se souviennent de vous ;
- ils ont des humeurs et des liens entre eux ;
- ils se racontent des rumeurs et t'envoient des lettres et des cadeaux ;
- ils vivent au rythme de ta partie : saisons, fêtes, anniversaires ;
- ils te demandent des petits services et tiennent un journal intime ;
- ils peuvent se fâcher, te pardonner, et même tomber amoureux.

L'IA utilisée est Google Gemini, avec l'offre gratuite.

---

## 1. Démarrage rapide

1. Mets ta clé Gemini dans `living-village\cle-gemini.txt` (obligatoire, à côté du jeu), et ne la partage jamais.
2. Lance le jeu. Le cerveau IA démarre tout seul, sans fenêtre, et s'arrête quand tu quittes.
3. Charge ta partie et va parler à un habitant. Choisis « J'm'ennuie ! » : l'habitant te parle avec l'IA, puis une fenêtre s'ouvre pour lui répondre.
4. Pour couper le mod, va dans le menu du jeu, onglet **Mods**, et désactive **Habitants IA**. Le changement est immédiat.

Le mod se trouve dans le dossier `living-village\`, à côté de `Nookery.exe`.

---

## 2. Ce que le mod sait faire

### Conversation libre
- Tu écris ta réponse avec le clavier du PC, ou avec la manette grâce au clavier AZERTY à l'écran.
  - Pour envoyer : **Entrée**, **Start**, ou le bouton **Envoyer**.
  - Pour effacer une lettre : **B** ou **X**.
  - Curseur : clique où tu veux dans la case. Au clavier comme à la croix de la manette : gauche/droite = une lettre, haut = fin du texte, bas = début (Début/Fin et Suppr marchent aussi au clavier). À la manette, le stick gauche parcourt les touches du clavier à l'écran.
- L'habitant répond en 2 ou 3 bulles et change d'expression selon ce qu'il ressent (joie, surprise, tristesse, gêne...).
- Tu peux discuter aussi longtemps que tu veux.
- **Raccourcis** : sous le clavier, des boutons mettent une phrase toute prête dans la case. Tu peux la modifier, puis l'envoyer. Ils changent selon ton amitié avec l'habitant :
  - jamais parlé : Bonjour !, Parle-moi de toi, Tes voisins ;
  - fâché : Pardon, On fait la paix ?, Ça va ?, Me rattraper ?, Compliment ;
  - connaissance : Ça va ?, Parle-moi de toi, Tu m'as vu ?, Tes voisins, Gentillesse ;
  - amis : Ça va ?, Des ragots ?, Tu m'as vu ?, Tes voisins, Tes passions, Compliment, Un cadeau ? ;
  - meilleurs amis : Ça va ?, Un secret ?, Des ragots ?, Un souvenir, Un conseil, Compliment, Un cadeau ? ;
  - sentiment : Tu penses à moi ?, Compliment tendre, Un secret ?, Ton idéal ?, Une fleur, Déclaration (Amour poussé), Ça va ? ;
  - en couple : Je t'aime, Tu m'as manqué, Tu penses à moi ?, Notre avenir, Un câlin ?, et Demande en mariage dès 80 ;
  - marié : Mots doux, Tu m'as manqué, Notre vie, Nos projets, Des ragots ?, Un câlin ?.
  - « Ça va ? », « Des ragots ? », « Tu m'as vu ? » et les raccourcis d'amour n'apparaissent que si leur option est active.
  - Si l'habitant t'a demandé un objet, un raccourci « **Donner : …** » apparaît en premier (voir Petites quêtes).
- Pour finir, utilise le bouton **Au revoir**, écris « au revoir », ou envoie une réponse vide. Le sujet est alors **clos** : la prochaine fois, l'habitant parlera d'autre chose.

### Si l'IA ne répond pas
Il arrive que Google soit surchargé ou que le quota de la minute soit atteint.
- L'habitant dit alors « Hein ? Pardon, j'étais dans la lune... ».
- Le cerveau renvoie ta question tout seul, jusqu'à 2 fois.
- En dernier recours, l'habitant te demande « Tu peux répéter ? », et ta question est déjà réécrite pour toi.

### Ton selon l'amitié
- **Fâché** : l'habitant te parle mal (froid, sec, boudeur) ; en dessous de -30, très mal (cassant, sarcastique), sans grossièretés. Il n'est jamais enthousiaste avec toi, même pour une fête ou son anniversaire. Dans le jeu, un habitant fâché a aussi tendance à t'éviter.
- **Connaissance** et **amis** : il parle normalement, avec gentillesse.
- **Meilleurs amis** : il te fait des confidences (secrets, doutes, projets, ce qu'il pense des voisins) et te demande conseil.
- **Sentiment** : il est tendre et ému, et c'est là que l'amour peut commencer (voir Amour).

### Personnalité et mémoire
- Chaque habitant a le caractère du jeu : normale, chipie, snob, paresseux, sportif ou grincheux.
- Kiki et Pierrot ont en plus une fiche détaillée : `personnalite-kiki.txt` et `personnalite-pierrot.txt`. Tu peux en créer une pour n'importe quel habitant (voir la partie 4).
- Les habitants se souviennent de vos conversations.
- Il y a **une mémoire par île** : `memoire-<île>-<n°>.json`. Une nouvelle île repart de zéro.
- Sur une même île, chaque joueur a ses propres souvenirs.

### Amitié avec toi
- Chaque message que tu envoies peut faire varier l'amitié de l'habitant avec toi :
  - poli : +1
  - compliment : +2
  - très touchant : +3
  - sec ou méchant : de -1 à -3
- C'est la vraie amitié de la sauvegarde : elle n'est gardée que si tu **sauvegardes** ta partie (quitter sans sauvegarder l'annule). Le jeu original s'en sert aussi, par exemple pour les photos des habitants.
- L'échelle affichée va de **-100 à +100**, valeurs exactes (un compliment +2 fait +2) :
  - fâché : moins de 0
  - connaissance : de 0 à 29
  - amis : de 30 à 49
  - meilleurs amis : de 50 à 69
  - sentiment : 70 et plus (c'est aussi là qu'un béguin peut naître)
- L'amitié peut vraiment devenir négative : le jeu d'origine la bloquait à 0, le mod le laisse descendre jusqu'à -100 (quand le mod est actif).
- Le bandeau en haut de la fenêtre de réponse montre l'amitié, l'humeur, l'effet de ton dernier message et le cœur (si l'option Amour est active).

### Initiatives
- Si tu passes près d'un habitant IA, il peut venir te parler de lui-même et lancer un vrai sujet de conversation.
- Un seul habitant à la fois : au moins 4 minutes entre deux discussions pour tout le village (réglable avec `initiative`).
- Chaque habitant attend aussi selon votre amitié depuis votre dernière discussion avec lui : ne te connaît pas / connaissance 20 min, amis 12 min, meilleurs amis 8 min, sentiment 5 min. Un habitant fâché ne vient jamais te parler de lui-même.

### Mode économie (Gemini saturé)

- Quand Gemini va bien, le cerveau prépare pour chaque habitant une réserve de répliques de secours dans sa voix, 3 par genre de message (question, compliment, méchanceté, tristesse, merci, bonjour, autre), refaite tous les 3 jours.
- Quand Gemini sature (quota de la minute atteint, ou 3 échecs d'affilée), l'habitant répond tout de suite au lieu de rester « dans la lune » : si tu lui as déjà posé (presque) la même question, il reprend sa vraie réponse d'alors ; sinon il prend une réplique de la réserve du bon genre (à une question précise, il avoue qu'il doit y réfléchir et te la renvoie, sans inventer de réponse).
- Une panne isolée garde la règle habituelle : « Hein ? Pardon, j'étais dans la lune » puis la question est renvoyée toute seule ; si elle échoue encore la 3e fois, c'est une réplique de réserve plutôt que « Tu peux répéter ? ».
- Si une phrase d'ouverture ne peut pas être écrite pendant la saturation, l'habitant reprend une ancienne ouverture (dite il y a 1 à 30 jours, jamais deux fois de suite).
- Réglable avec `economie` dans `config.txt` (`0` = désactivé).

### Album de souvenirs

- Chaque jour de jeu, le cerveau choisit la phrase la plus marquante échangée entre toi et un habitant (la tienne ou la sienne) et lui écrit une petite légende, comme une photo.
- La photo du jour se refait toutes les 6 nouvelles phrases environ, puis reste pour toujours (60 jours gardés).
- À voir dans le Livre, page « Album ».

### Visites
- Une fois par jour de jeu (entre 8 h et 20 h), un habitant qui est ton ami (amitié 30 et plus, jamais fâché) peut venir t'attendre devant chez toi.
- Le cerveau le choisit (plus il t'aime, plus il a de chances) et lui donne une raison : une nouvelle à raconter, prendre de tes nouvelles, un conseil à demander... En couple, c'est une surprise.
- Le jeu le place près de ta maison, hors de ta vue. Quand tu sors de chez toi ou que tu passes par là, il vient te parler et t'explique pourquoi il est venu.
- Une dizaine de minutes de jeu après la discussion, il rentre chez lui. Si tu ne viens pas, il repart au bout de 2 h de jeu.
- Réglable avec `visites` dans `config.txt` (`0` = jamais).

### Relations entre habitants
- En arrière-plan, deux voisins se croisent de temps en temps. Une petite scène s'invente (discussion, service rendu, dispute...) et leur lien évolue. Par défaut, une rencontre toutes les 12 minutes de jeu.
- Ce que tu racontes à un habitant sur un voisin peut aussi changer leur lien.
- L'échelle des liens va de -100 à +100 :
  - ne s'entendent pas : -40 et moins
  - un peu froids : de -39 à -10
  - neutre : de -9 à +29
  - s'apprécient : de +30 à +69
  - très proches : +70 et plus
  - Se brouiller va vite, devenir proches demande beaucoup de bons moments.
- Tu peux voir tous ces liens dans l'onglet **Relations** du menu.

### Humeur du jour (option)
- Chaque matin, chaque habitant se lève avec une humeur qui dépend de son caractère.
- Les humeurs possibles : ravi, joyeux, content, neutre, pensif, fatigué, triste, agacé, vexé, en colère.
- L'humeur change selon ce que tu dis, les cadeaux et les rencontres.
- Une émotion forte que tu as provoquée dure environ 3 heures. Une rencontre ne l'efface pas, elle peut seulement la consoler un peu.

### Mémoire de tes actions (option)
- Le jeu lit dans la sauvegarde ce que tu fais :
  - tes poches et tes clochettes ;
  - le remboursement de ton prêt ;
  - la pêche, les insectes, les fruits ;
  - les ventes, les achats, les cadeaux, les dons au musée ;
  - les lieux visités.
- Les habitants peuvent t'en parler. Par exemple : « Carla m'a dit que tu ramassais des pêches ! ».

### Rumeurs (option)
- Une rumeur naît de trois façons :
  - un voisin a vu une de tes actions (une vente, un cadeau, un don, un prêt remboursé) ;
  - tu as confié un potin à un habitant ;
  - une scène entre voisins était croustillante.
- Les rumeurs passent d'un habitant à l'autre lors des rencontres et **se déforment** un peu à chaque fois. Certains n'y croient pas.
- Les rumeurs sont propres à chaque île. Sur une île, elles sont communes à tous les joueurs.
- La page **Rumeurs** du Livre montre d'où vient chaque rumeur, qui la connaît, de qui il la tient et sa version.

### Réconciliation
- Un habitant fâché (amitié sous 0) n'est pas rancunier pour toujours.
- **Excuses** : des excuses sincères font remonter son amitié, jusqu'à +8, une fois par jour. Une phrase banale ne suffit pas.
- **Service** : demande-lui comment te faire pardonner (raccourci « Me rattraper ? »). Il peut te réclamer un objet : le lui donner le ramène directement à +5.
- **Pardon** : il ne te pardonne vraiment qu'une fois son amitié repassée en positif. Il te le dit, son humeur s'améliore et la nouvelle circule au village.

### Le monde autour d'eux
- Les habitants suivent la **date et l'heure de ta partie** (pas celles du PC).
- **Saison** : ils parlent de l'hiver, des cerisiers, de la chaleur ou des feuilles mortes.
- **Fêtes** du calendrier du jeu (Noël, réveillon, Halloween, feux d'artifice, concours de pêche, Kéké à la gare...) : ils en parlent le jour même et les jours d'avant, et commencent par ça si vous n'en avez pas encore parlé.
- **Leur anniversaire** : chaque habitant a une date fixe (inventée, la même pour toujours), visible sur sa page du Livre. Ce jour-là, il aimerait qu'on le lui souhaite.
- **Ton anniversaire** : celui enregistré dans ta partie (un habitant te le demande parfois, ou règle-le dans l'onglet Mods). Tes amis te le souhaitent, et chaque habitant à 30 d'amitié ou plus t'envoie un cadeau par la poste, une fois par an.

### Petites quêtes
- De temps en temps, un habitant te demande de lui apporter un objet, avec une raison à lui : un fruit, des cerises, un poisson, un insecte, un coquillage, ou un champignon en novembre. Il peut aussi le demander pendant une discussion. Un habitant fâché ne le fait que pour se faire pardonner.
- Le jeu GameCube n'a pas de bouton pour offrir un objet : quand tu l'as dans tes poches, ouvre une discussion avec lui et appuie sur le raccourci « **Donner : …** ». L'objet est retiré de tes poches et la phrase « Tiens, voilà ce que tu m'avais demandé » est prête : il ne reste qu'à l'envoyer. Sinon, la phrase dit que tu le lui apportes bientôt.
- Récompense : il est ravi, son amitié monte de 5 et il t'envoie un cadeau de remerciement par la poste.
- Sans l'objet au bout de 2 jours, il laisse tomber, un peu déçu.

### Journal intime
- Chaque habitant IA écrit une page de journal par jour de jeu, à la première personne : ce qu'il a vécu, ce qu'il pense vraiment de toi et de ses voisins, ses petits secrets.
- Il écrit dès qu'il s'est passé quelque chose dans sa journée, sinon le soir après 19h. Les pages arrivent une par une, environ toutes les 4 minutes, pour économiser les appels.
- Les 7 dernières pages, avec la date et l'humeur, sont sur sa page du Livre.

### Cadeaux et lettres
- Si un habitant te promet un cadeau en discutant, il te l'envoie par la poste quelques minutes plus tard, avec une lettre. Le cadeau peut être une friandise, un meuble, un vêtement, un tapis, un papier peint ou du papier à lettres.
- Il arrive aussi qu'un habitant qui te connaît bien t'écrive une **lettre spontanée** : 2 par jour au maximum par défaut.

### Amour (options)
- **Amour (discret)**, activé par défaut :
  - Dès 70 d'amitié (et au moins 8 messages échangés), un habitant qui peut être attiré par toi a le **béguin** pour toi. S'il ne peut pas l'être, il t'adore comme un ami très cher, sans romance.
  - Il rougit, te fait des compliments et t'écrit des lettres plus tendres, mais sans te l'avouer.
- **Amour (poussé)**, désactivé par défaut. En plus du béguin :
  - Un habitant très proche (85 et plus) peut **se déclarer**. Tu peux accepter ou refuser.
  - Tu peux aussi te déclarer toi-même.
  - Un couple se forme si l'habitant le veut bien.
  - Les autres habitants qui avaient le béguin pour toi deviennent jaloux, et la nouvelle circule en rumeur.
  - **Mariage** : après au moins un jour en couple, avec 90 d'amitié et pas mal de discussions, ton amoureux ou ton amoureuse peut te demander en mariage. Tu peux aussi faire ta demande toi-même (raccourci « Demande en mariage », il faut 80 d'amitié). Le jour du mariage, tu reçois un cadeau souvenir par la poste, tout le village l'apprend (rumeur) et se réjouit, sauf ceux qui avaient le béguin pour toi. Chaque mois, à la date du mariage, ton époux ou ton épouse fête votre anniversaire.
  - Si l'amitié tombe trop bas (moins de 30), le couple ou le mariage se sépare.
  - Deux habitants très proches peuvent aussi tomber amoureux entre eux.
- **Ton personnage est attiré par** : rempli automatiquement selon ton personnage (garçon → les filles, fille → les garçons) ; tu peux choisir les filles, les garçons ou les deux.
  - Chaque habitant a aussi sa propre orientation (l'autre genre, le même genre ou les deux), fixée une fois pour toutes.
  - Tous les couples sont possibles : garçon/fille, garçon/garçon, fille/fille.
- Tout reste mignon et tout public.

### Le Livre du village
Le Livre est un onglet du menu du jeu. Il contient :
- un **sommaire** avec tes amitiés ;
- le **Guide** : tout ce que les habitants savent faire (ton selon l'amitié, raccourcis par palier, amour, humeurs, rumeurs, monde, quêtes, réconciliation, journal, commandes de la discussion) ;
- le **Lexique** : les chiffres (paliers d'amitié, liens entre habitants) et les symboles ;
- la page **Rumeurs** ;
- une page par habitant : amitié, humeur, cœur, anniversaire, demande en cours et services rendus, résumé de vos conversations, souvenirs, **journal intime**, ce qu'il pense des autres, chronique de ses rencontres.

Dans la liste des habitants du Livre et dans l'onglet **Relations**, chacun a une bulle de couleur avec son palier, son amitié exacte et son état amoureux (par exemple « sentiment 86 · béguin »).

---

## 3. Réglages dans le jeu (menu, onglet Mods)

| Réglage | Par défaut | Effet |
|---|---|---|
| Version française | activé | Textes du jeu en français (au prochain lancement) |
| Habitants IA | activé | Active ou coupe tout Living Village, tout de suite |
| Langue des habitants | Français | `Français` ou `English` : répliques, lettres, Livre et fenêtre de discussion |
| Rumeurs entre habitants | activé | Les ragots naissent, circulent et se déforment |
| Humeur du jour | activé | Désactivé : les habitants restent d'humeur neutre |
| Mémoire de tes actions | activé | Désactivé : le jeu ne note plus rien |
| Amour (discret) | activé | Béguins secrets |
| Amour (poussé) | désactivé | Déclarations, couples, jalousie |
| Ton personnage est attiré par | l'autre genre | Rempli automatiquement (garçon → les filles, fille → les garçons) ; ou les filles, les garçons, les deux |
| Ton anniversaire : jour / mois | celui de ta partie | Ta date d'anniversaire, écrite directement dans ta partie (charge-la d'abord, puis sauvegarde) |
| Désactiver Résetti | activé | Quitter sans sauvegarder ne fait plus venir Résetti |

### Jouer en anglais

1. Mets **Langue des habitants** sur `English`, et désactive **Version française**. Le disque européen devient alors inutile.
2. Relance le jeu (la version française ne change qu'au lancement).

Choisis la langue avant de commencer un village : les souvenirs, résumés et rumeurs déjà écrits restent dans leur langue, les
tics de langage gardent celle de la partie, et certains habitants changent de nom entre les deux versions, donc de mémoire.
En anglais, le clavier à l'écran passe en QWERTY.

Ces réglages sont enregistrés dans `config.json`, à côté du jeu. Le jeu les transmet au cerveau par `living-village\options.txt`.

---

## 4. Réglages avancés : `living-village\config.txt`

Ce fichier contient une ligne par réglage, au format `nom = valeur`. Une ligne qui commence par `#` est un commentaire.

| Réglage | Par défaut | Effet |
|---|---|---|
| `habitant` | `tous` | Habitants pilotés par l'IA : `tous`, ou des noms séparés par des virgules (ex. `Kiki, Pierrot`) |
| `texte` | (phrase d'exemple) | Réplique de secours si l'IA n'a rien de prêt. `{joueur}` = ton nom, `{tic}` = son tic de langage, `\|` = nouvelle bulle |
| `texte_en`, `au_revoir_en` | | Les mêmes phrases quand la langue est `English` |
| `au_revoir` | `A plus tard, {joueur} !` | Phrase de l'habitant quand tu dis au revoir |
| `initiative` | `4` | Pause minimum (minutes) entre deux interpellations pour tout le village ; chaque habitant attend en plus 5 à 20 min selon l'amitié (`0` = jamais) |
| `rencontre` | `12` | Minutes entre deux rencontres de voisins (`0` = jamais) |
| `cadeau` | `3` | Minutes avant qu'un cadeau promis arrive par la poste |
| `lettres` | `2` | Lettres spontanées par jour (`0` = jamais) |
| `visites` | `1` | Visites devant chez toi par jour de jeu (`0` = jamais) |
| `economie` | `1` | Mode économie : répliques de réserve quand Gemini sature (`0` = désactivé) |
| `visite_test` | `0` | Essai : une visite certaine N minutes après la précédente, sans limite ni horaire (`0` = normal) |
| `lettre_minutes` | `40` | Écart minimum entre deux lettres spontanées, en minutes |
| `modele` | `gemini-3.5-flash-lite, gemini-3.5-flash` | Modèles Gemini essayés, dans l'ordre |
| `cerveau_auto` | `1` | `0` = le jeu ne lance plus le cerveau : lance alors `lancer-cerveau.bat` toi-même pour voir sa fenêtre |

Le jeu relit la plupart de ces réglages au lancement, et le cerveau les relit en continu.

### Ajouter de l'amitié à la main (tests)
Crée `living-village\ajout-amitie.txt` avec une ligne par habitant (points sur l'échelle -100..+100) : `Kiki = 4` met l'amitié de Kiki à 4 exactement, `Kiki = +4` ou `Robert = -30` ajoute ou retire des points. Le cerveau s'en sert aussi pour les récompenses des petites quêtes. Le jeu l'applique une seule fois quand ta partie est chargée, puis renomme le fichier en `ajout-amitie-fait.txt`. Sauvegarde ta partie pour garder le résultat.

### Fiche de personnalité
Pour donner une vraie histoire à un habitant, crée le fichier `living-village\personnalite-<nom>.txt`. Écris le nom en minuscules et sans accents, par exemple `personnalite-carla.txt`.

Écris-y en quelques phrases :
- son passé ;
- ses goûts ;
- sa façon de parler ;
- ses petits secrets.

La fiche remplace la description générique de son caractère.

### Clé Gemini
La clé doit **obligatoirement** être dans le fichier `cle-gemini.txt`, dans le dossier `living-village\` à côté du jeu (le cerveau ne la cherche nulle part ailleurs).

**Si tu copies le jeu ailleurs** (autre disque, launcher…) : copie tout le dossier `living-village\`, clé comprise. Sans clé, le cerveau ne démarre pas, `cerveau.log` le dit, et les habitants répondent « Pardon, j'avais la tête ailleurs… Tu peux répéter ? ». Python doit aussi être installé sur le PC.

---

## 5. Fichiers du dossier `living-village\`

| Fichier | Rôle |
|---|---|
| `config.txt` | Réglages avancés (partie 4) |
| `options.txt` | Options du menu Mods, écrites par le jeu (ne pas modifier) |
| `cerveau.py` | Le cerveau IA (Python) |
| `lancer-cerveau.bat` | Lancement manuel du cerveau, avec sa fenêtre |
| `cerveau.log` | Journal du cerveau : utile en cas de souci |
| `personnalite-*.txt` | Fiches de personnalité |
| `memoire-<île>-<n°>.json` | Mémoire de l'île : conversations, humeurs, rumeurs, amours, actions |
| `livre.json` | Contenu du Livre, recalculé par le cerveau |
| `contexte.txt`, `habitants.txt`, `en-jeu.txt` | Ce que le jeu dit au cerveau (heure, météo, voisins, amitiés...) |
| `monde.txt` | Date et heure de la partie, fêtes du jour, ton anniversaire (écrit par le jeu toutes les 30 s) |
| `replique-<nom>.txt` | Prochaine phrase d'ouverture préparée pour cet habitant |
| `question-`, `reponse-`, `fin-`, `cadeau-`, `quete-donnee-<nom>.txt` | Échanges en cours entre le jeu et le cerveau (temporaires) |
| `actions.txt`, `liens.txt` | Actions du joueur et changements de liens à traiter |
| `visite.txt`, `visite-lue.txt`, `visite-faite.txt` | Visite choisie par le cerveau, prise en compte par le jeu, puis faite |

Pour **remettre une île à zéro**, ferme le jeu, puis supprime son `memoire-<île>-<n°>.json` et `livre.json`.

---

## 6. Économie d'appels (offre gratuite Gemini)

Le cerveau limite ses appels à l'IA sans ralentir tes réponses :
- **tes questions passent toujours en premier** ;
- le travail de fond (répliques préparées, rencontres, lettres, journal, livre) n'a lieu que pendant une partie, et avec au moins 4 secondes entre deux appels ;
- quand Google répond « quota atteint », le cerveau met le travail de fond en pause pendant le délai indiqué au lieu d'insister.

- **mode économie** (`economie = 1`, voir plus haut) : quand Gemini sature, l'habitant ne reste plus « dans la lune » : il reprend sa vraie réponse à une question déjà posée, sinon une réplique de réserve du bon genre.

Si les habitants répondent souvent « j'étais dans la lune », c'est que le quota gratuit est épuisé. Attends une minute, ou réduis `rencontre` et `lettres`.


---

## 7. En cas de souci

| Problème | Solution |
|---|---|
| L'habitant dit la réplique d'origine du jeu | L'IA n'avait rien de prêt (quota). Reparle-lui dans une minute |
| Rien ne se passe du tout | Vérifie que **Habitants IA** est activé, puis regarde `cerveau.log` |
| « Pas de clé Gemini » dans le journal | Mets ta clé dans `cle-gemini.txt` (voir partie 4) |
| Le cerveau ne démarre pas | Python est-il installé ? Sinon, lance `lancer-cerveau.bat` pour voir l'erreur |
| Deux fenêtres de cerveau | Une seule tourne à la fois : la deuxième s'arrête toute seule |

Le cerveau ne contient aucun code propre à la GameCube : il communique avec le jeu par de simples fichiers texte. Il pourra donc servir plus tard à Project Dodo.
