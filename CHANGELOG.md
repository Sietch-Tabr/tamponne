# Historique des versions

Toutes les évolutions notables de Tamponné, de la plus récente à la plus
ancienne. Le détail de chaque version est aussi publié sur la page
[Releases](https://github.com/Sietch-Tabr/tamponne/releases) du dépôt.

## [1.7.18] — 2026-12-24

La 1.7.17 n'a pas été publiée : son tag, posé par erreur, contient la 1.7.16.

### Confidentialité

- Le journal ne contient plus l'adresse des offres quand un site ne répond pas (il en restait en 1.7.16, contrairement à ce qu'annonçaient ses notes) : seul le nom du site est gardé
- Les noms des PDF archivés et des exports n'y figurent plus non plus

## [1.7.16] — 2026-12-23

### Nouveautés

- Recherche : « Annuler la recherche » arrête une recherche en cours
- Réglages : après « Au prochain lancement », l'avis indique que la mise à jour est programmée et permet d'y renoncer
- Suivi : un événement (refus, réponse…) peut être ajouté quand l'offre est dépubliée, tant que le dossier est ouvert
- Clavier : le calendrier se parcourt aux flèches, le registre suit la ligne choisie et replier un groupe garde la position

### Corrections

- Fermer la fenêtre n'attend plus la fin de la vérification de toutes les offres suivies
- Une source qui n'a pas tout chargé est signalée « liste incomplète »
- Sauvegarde : un fichier endommagé ou protégé par un mot de passe donne un message clair
- Un enregistrement impossible (disque plein, droits) est signalé au lieu de rester sans effet
- Une page de maintenance n'est plus archivée à la place du PDF, et « archive PDF » n'apparaît que si le fichier existe
- Une demande supprimée puis recréée sous le même nom marque de nouveau ses offres « Nouveau »
- Un filtre du registre sans résultat le dit, et un bouton désactivé se voit
- La fenêtre ne descend plus sous 1180 × 700, taille où les boutons débordaient
- Export : le total approximatif, faux avec plusieurs sources, est retiré
- macOS et Linux : un autre programme bash n'empêche plus l'ouverture de Tamponné

### Confidentialité

- Le journal ne contient plus la référence ni l'adresse des offres suivies

## [1.7.15] — 2026-12-22

### Corrections

- La mise à jour n'est plus bloquée sur les postes dont uv ne sait pas télécharger Python 3.15.3 : Python 3.15 suffit de nouveau
- Quand l'installeur ajoute un second uv, c'est bien lui qui est utilisé pour le nouvel essai

### Diagnostic

- Un échec de mise à jour nomme sa cause (mise à jour de uv, connexion ou proxy, Python introuvable, disque plein, fichier bloqué)
- Le « Détail » donne les étapes en échec, les uv présents et leur version, le Python demandé, le proxy et l'erreur complète
- Le journal garde le second essai en mode détaillé, sans identifiants ni adresse du proxy

## [1.7.14] — 2026-12-22

### Sécurité

- Une nouvelle version n'est plus installée d'office au lancement suivant : il faut choisir « Installer et redémarrer » ou « Au prochain lancement » dans Réglages
- Une redirection d'un site vers une adresse non chiffrée (`http`) est refusée
- Python 3.15.3 au minimum, pour ses correctifs de sécurité : il est téléchargé au premier lancement s'il manque

### Corrections

- Suivi : tamponner une offre déjà suivie demande confirmation au lieu d'effacer son historique sans prévenir ; la fiche enregistrée est gardée si le site ne répond pas
- Suivi : deux offres sans référence ne partagent plus le même dossier ; l'archive PDF ne peut plus rester tronquée
- Fermer la fenêtre pendant une recherche l'abandonne au lieu de figer l'application jusqu'à la fin
- Registre : la case « Nouvelles seulement » ne reste plus cochée quand le filtre est désactivé
- Données : un fichier de dossiers ou de demandes illisible est copié en `.corrompu` avant d'être réécrit
- Sauvegarde : un contenu mal formé est refusé à l'import au lieu de faire planter le Suivi
- Sources : le type de poste ignoré par FHF et Passerelles est signalé, et la notice dit ce que chaque site applique
- L'en-tête compte les sources réellement activées

### Dépendances

- soupsieve 4.1.6, mypy 2.5.0, hatchling figé en 1.33.0

## [1.7.13] — 2026-12-16

### Corrections

- Fonction publique hospitalière : la ville d'une offre est lue même quand l'établissement la donne avec une parenthèse imbriquée (« … (REIGNIER (74)) »), elle restait vide et collée au nom de l'employeur

### Dépendances

- urllib3 2.8.1 : correctifs de sécurité (en-têtes de proxy exposés dans les tunnels, flux gzip multi-membres, tailles de blocs négatives, flux Brotli en boucle)
- soupsieve 4.1.5, packaging 26.4, librt 0.17.0

## [1.7.12] — 2026-12-08

### Corrections

- Choisir le service public : le domaine métier de chaque offre s'affiche de nouveau (le site a changé le balisage du tag de domaine)

### Dépendances

- PySide6 6.12.1 (version corrective de Qt 6.12)

## [1.7.11] — 2026-11-26

### Corrections

- Mise à jour derrière un proxy d'entreprise : la vérification lit désormais le flux des publications de `github.com` au lieu de l'API `api.github.com`, que ces proxys bloquent ; l'archive est téléchargée depuis `github.com` (redirigée vers `codeload.github.com`)
- Les notes de version du flux sont converties en texte mis en forme pour l'avis de mise à jour
- La limite de 60 vérifications par heure de l'API ne s'applique plus : l'avis d'erreur « quota épuisé » est retiré, le refus 403 ou 429 désigne `github.com` et `codeload.github.com`

## [1.7.10] — 2026-11-25

### Corrections

- Réglages › Avis de mise à jour : quand GitHub ne peut pas être interrogé, l'avis dit désormais pourquoi et quoi faire, sur des lignes distinctes, au lieu d'une seule ligne de texte brut ; le détail technique est isolé dans un bloc à part
- Quota de requêtes GitHub épuisé (limite de 60 par heure et par adresse internet, partagée derrière un proxy d'entreprise) : l'avis l'explique et donne l'heure de reprise
- Un refus HTTP 403 ou 429 qui n'est pas un quota épuisé (proxy qui bloque `api.github.com`) n'est plus présenté comme un quota ; proxy demandant une authentification (407), panne de GitHub (5xx) et réponse coupée ou altérée en route ont chacun leur message

## [1.7.9] — 2026-11-23

### Nouveautés

- Tamponné est désormais distribué sous licence GNU GPL version 3 ou ultérieure : le fichier `LICENSE` accompagne l'application et le README indique la licence de chaque composant

### En coulisses

- Intégration continue sur GitHub : les tests tournent sous Linux, macOS et Windows, avec la vérification des types ; analyse de sécurité CodeQL, mises à jour de bibliothèques proposées chaque semaine par Dependabot, politique de sécurité et modèles de tickets
- Tests : sous Windows, le lanceur ouvrait une vraie boîte de dialogue qui bloquait la série ; elle est isolée et neutralisée, et les cas propres à POSIX (droits, chemins, fichier ouvert) y sont ignorés
- Tests : l'échec de mise à jour mémorisé par deux tests s'écrivait dans le vrai dossier `data/` ; il est redirigé comme les autres données

## [1.7.8] — 2026-11-14

### En coulisses

- Version de contrôle : seul le numéro change, pour vérifier une seconde mise à jour depuis GitHub à partir d'une installation issue d'une archive GitHub (la 1.7.7)

## [1.7.7] — 2026-11-13

### Bibliothèques

- `soupsieve` passe en 4.1 : ses sélecteurs deviennent sûrs entre threads (les pages des sites sont lues en parallèle) et plusieurs cas rares de `:lang()` et de valeurs d'attribut se terminant par un saut de ligne sont corrigés ; les sélecteurs utilisés par Tamponné (`button.text-clamp--cta`, `.block-table li strong`, `[data-reference]`) donnent les mêmes résultats
- `mypy-extensions` passe en 1.2.0 (outil de développement, sans effet sur l'application)

### En coulisses

- Tests : paramètres, variables et fonctions jamais lus retirés, doublures simplifiées par des `Mock` et une doublure de source partagée (`tests/doubles.py`), sans changer le comportement
- Première version dont l'archive de mise à jour est créée directement par GitHub

## [1.7.6] — 2026-11-13

### Nouveautés

- Le projet déménage sur GitHub : l'application y cherche désormais ses mises à jour, vérifie que l'archive téléchargée vient bien de `codeload.github.com`, et dit clairement quand GitHub limite les requêtes
- Les messages d'erreur, l'aide et le README renvoient vers GitHub pour les signalements

### En coulisses

- Le raccourci du menu des applications sous macOS porte l'identifiant `io.github.sietch-tabr.tamponne` (appliqué à la prochaine création du raccourci)
- Contrôle de types : pyright analyse aussi le code propre à Windows, au lieu de le griser comme inaccessible
- Comparaison avec la maquette : l'avis de mise à jour de démonstration est posé sur tous les écrans dont la maquette montre la pastille de l'onglet Réglages, et la copie de la maquette de l'aide reprend la phrase sur le mot-clé que l'application affichait déjà

## [1.7.5] — 2026-11-06

### Corrections

- Mise à jour : une installation interrompue ne rejoue plus la même mise à jour à chaque démarrage, et une erreur de disque pendant l'installation s'affiche en clair
- Données : un fichier de demandes, de suivi ou de sources vide ou mal formé ne fait plus planter l'application, il est traité comme corrompu
- Sauvegarde : l'import refuse un fichier dont les données ne sont pas valides ou dont un nom de PDF est interdit sous Windows, n'est plus bloqué par un import précédent interrompu, et permet de revenir en arrière en important la copie de sécurité
- Fiche de poste : un bloc d'informations du site au format inattendu laisse les champs vides au lieu de faire échouer la lecture
- Fermeture : les tâches en arrière-plan se terminent complètement avant d'être libérées, ce qui écarte un risque de plantage de Qt

### Bibliothèques

- `soupsieve` passe en 4.0.1 (sans effet sur les sélecteurs utilisés)
- Proxy HTTPS : le certificat du système est transmis au proxy lui-même, comme l'exige `urllib3` 2.8, et les identifiants du proxy acceptent les caractères accentués

### En coulisses

- Code mort retiré (résumé de recherche de l'ancienne interface), références périmées corrigées dans les commentaires
- Contrôle de types : version de Python précisée pour pyright

## [1.7.4] — 2026-10-30

### Nouveautés

- Suivi : les dossiers en cours sont plus compacts (le titre à gauche et la référence alignée à droite sur une même ligne, les liens au ras du bord inférieur, les tampons en bas à droite)
- Fiche de poste : une croix en haut à droite ferme la fenêtre, en plus du bouton « Fermer »

### Corrections

- Fiche de poste : le pied de la fenêtre passe à la ligne quand les boutons ne tiennent pas sur une ligne, au lieu de sortir de la fenêtre (« Fermer » devenait inaccessible sous Windows) ; « Tamponner pour suivi » disparaît une fois le dossier ouvert
- Maquette de la fiche de poste : boutons dans le pied de la fenêtre, comme dans l'application

## [1.7.3] — 2026-10-30

### Corrections

- Recherche : le bouton « Créer une demande » débordait de sa place ; il devient « Classer » (avec une infobulle), à sa taille naturelle à côté de « RAZ », et la fenêtre qu'il ouvre s'appelle « Classer la demande »
- Fiche de poste : « Tamponner pour suivi » reprend le style tampon (violet, légèrement penché) du registre

### En coulisses

- Outil de comparaison de la maquette : arrête les tâches en cours avant de quitter, ce qui évitait un plantage de Qt à la sortie

## [1.7.2] — 2026-10-30

### Nouveautés

- Fiche de poste : « Tamponner pour suivi » ouvre un dossier depuis la fiche, comme dans le registre ; il devient « Dossier ouvert » (grisé) quand l'offre est déjà suivie, ce qui évite de repartir d'un historique vierge

### Corrections

- Fiche de poste : « Postuler » et « Consulter en ligne » ne mènent plus à la même page ; sans lien de candidature propre (Passerelles) ou si ce lien est celui de l'offre, un seul bouton « Postuler sur le site » ouvre la page de l'offre
- Une « fiche » ne désigne plus que la fiche de poste : la recherche enregistrée devient une « demande » (« Créer une demande », « Mes demandes de recherche », « Nouvelle demande », « Modifier la demande », « Dupliquer la demande »), dans l'interface, l'aide et la maquette

## [1.7.1] — 2026-10-30

### Corrections

- Fiche de poste (Choisir le service public) : les listes à puces sont rendues, les titres de section (« Profil recherché », « Niveau d'études minimum requis », « Éléments de candidature ») sont sur leur propre ligne, le tableau niveau/spécialisation se lit « Niveau : … » et le texte du bouton « Afficher la suite » n'apparaît plus dans la description

### En coulisses

- Mise à jour des dépendances : mypy 2.4.1

## [1.7.0] — 2026-10-28

### Nouveautés

- Fiche de poste : Postuler, Consulter en ligne et Voir la copie archivée passent dans le pied de la fenêtre, à côté de Fermer, et restent visibles pendant le défilement ; la fiche gagne la place qu'ils occupaient
- Aide : précise que le mot-clé est transmis tel quel au moteur de chaque site, qui classe par pertinence sans exiger le mot exact (« SI1 » place les offres « SI1 » en tête, puis propose « SI », « SI3 » ou « SIC »)

### Corrections

- Suivi : la suggestion de relance se calcule sur la date fournie à l'écran au lieu de la date réelle du jour, ce qui rendait un test dépendant de la date

### En coulisses

- Mise à jour des dépendances : soupsieve 3.0.4, pytest 9.2.0, pluggy 1.7.0, ast-serialize 0.13.1

## [1.6.2] — 2026-10-16

### Corrections

- Une erreur imprévue pendant une recherche, une vérification des offres, la vérification de mise à jour ou le chargement d'une fiche ne fige plus l'écran sur « en cours » : l'erreur est signalée et la recherche suivante reste possible
- Un fichier de données tenu un instant par l'antivirus (Windows) ne fait plus échouer une recherche ni l'ouverture d'une fiche : l'écriture est retentée, puis reportée
- Le préchargement d'une fiche de poste n'affiche plus de message d'erreur en cas d'échec ; la consultation demandée, elle, le signale toujours
- Mise à jour : l'archive téléchargée doit rester sur Codeberg et ne pas dépasser 100 Mo, le marqueur de mise à jour est vérifié, les droits des fichiers extraits ne sortent plus de leur dossier, et `src/` n'est plus purgé si la publication n'en contient pas
- Réseau : une redirection invalide ou une réponse démesurée donne une erreur lisible ; les cookies effacés par un site sont mieux pris en compte
- Fichiers de données (`cache.json`, `offres.json`) abîmés ou d'un autre format : ils sont reconstruits au lieu de faire échouer l'application
- Lanceur : le dossier personnel est masqué du journal quelle que soit la casse (Windows), et un programme introuvable donne un message clair
- Export HTML : les liens s'ouvrent avec `rel="noopener noreferrer"`

### En coulisses

- Les fiches de poste consultées sont écrites par lots de dix sur le disque (et à la fermeture) au lieu de réécrire le fichier à chaque fiche
- Une source en échec est identifiée par un signal dédié au lieu de relire le texte de l'avertissement
- Fonctions trop longues découpées (orchestration de la recherche, résumé des filtres, fiches de profil, notes de version, lecture du formulaire de Passerelles), code mort retiré, style homogène

## [1.6.1] — 2026-10-16

### Nouveautés

- Suivi : les offres des dossiers ouverts sont vérifiées automatiquement à l'ouverture de l'écran, une fois par jour ; une offre retirée est datée dans l'historique par un tampon d'information (le statut ne change pas) et un post-it prévient que le poste est probablement pourvu
- Suivi : « Vérifier les offres » revérifie aussi les offres déjà marquées dépubliées d'un dossier ouvert ; si l'offre est de retour, la dépublication disparaît
- Consultation : la fenêtre de la fiche de poste s'ouvre tout de suite avec « Chargement… » ; la fiche est préchargée à la sélection d'une ligne et gardée un jour, jamais une offre dépubliée
- Recherche : la lecture des fiches affiche sa progression (« fiches 120/300 ») et la barre continue d'avancer

### Corrections

- FHF : la recherche s'arrêtait à 100 pages et manquait l'essentiel du portail (Seine-Saint-Denis : 16 offres trouvées sur 245) ; elle interroge maintenant le site département par département et n'a plus besoin de lire les fiches
- Passerelles (Bercy) : catégorie, région, domaine et organisme sont filtrés par le site lui-même, la recherche lit quelques pages et fiches au lieu de 50 pages et près de 400 fiches
- Offres retirées : un 404 ou une page d'erreur n'est plus pris pour une dépublication quand le site est en panne ou en maintenance (l'accueil du site est contrôlé) ; une source qui ne trouve rien est contrôlée de même au lieu de passer pour une recherche vide
- Passerelles : une offre sans aucun lieu n'est plus gardée quand un lieu est demandé

### En coulisses

- Réseau : client HTTP partagé (nouvelle dépendance urllib3) qui réutilise les connexions, demande les pages compressées (4,4 Mo deviennent 185 Ko chez Choisir le service public) et conserve le proxy et les certificats du système
- Choisir le service public : seules les cartes d'offres sont analysées, 540 ms au lieu de 45 ms par page ; pages lues 3 à la fois, FHF 4 à la fois
- Interface : l'avancement, la sélection et le formulaire n'émettent plus un signal unique (17 fois moins de travail d'interface par page lue) ; les écrans autres que l'onglet courant sont créés après la première image
- Une recherche large sur les trois versants passe de 247 s à 10 s

## [1.6.0] — 2026-10-16

### Nouveautés

- Consultation : un double-clic (ou Entrée) sur une offre ouvre sa fiche de poste dans l'application ; le site ne s'ouvre que par « Consulter en ligne »
- Recherche : la lecture des fiches affiche sa progression (« fiches 120/300 ») au lieu de rester sur « page 50/50 »

### Corrections

- Passerelles (Bercy) : catégorie, région, domaine et organisme de rattachement sont maintenant filtrés par le site lui-même quand ils s'y rattachent sans ambiguïté ; une recherche qui lisait 50 pages et près de 400 fiches (plus d'une minute, bien davantage derrière un proxy) en lit quelques-unes
- Passerelles : une offre sans aucun lieu n'est plus gardée quand un lieu est demandé (elle sortait par exemple pour la Haute-Marne)
- Recherche : une offre dont le lieu de la liste est hors de la demande est écartée sans lire sa fiche
- Recherche : la barre de progression compte aussi la lecture des fiches

## [1.5.0] — 2026-10-16

### Nouveautés

- Avis de mise à jour : les notes réunissent toutes les versions publiées depuis celle installée, et non plus seulement la dernière
- Localisation : un département se trouve aussi par son numéro (« 75 », « 92 ») et s'affiche « Paris (75) »
- Lanceurs : les messages de Tamponné (installation ou mise à jour de uv, téléchargement de Python) s'affichent en bandeau bleu, bien distincts des sorties de uv
- Lanceurs : Tamponné ne s'ouvre plus qu'une fois à la fois ; un double-clic répété ou un clic de trop prévient que l'application est déjà ouverte au lieu de relancer l'installation ou d'ouvrir une deuxième fenêtre

### Corrections

- Recherche : Passerelles (Bercy) et FHF ne renvoyaient pas seulement les offres du lieu, de la catégorie et du domaine demandés ; ces critères sont maintenant appliqués par Tamponné, d'après la liste et la fiche de chaque offre (département, catégorie, domaine, direction, expérience, management, télétravail)
- Recherche : le lieu d'une offre que le site n'indique pas dans sa liste est lu sur sa fiche
- Recherche : Emploi territorial ignorait une région choisie comme localisation ; elle est remplacée par ses départements
- Recherche : la date de publication est appliquée aux sources dont le site ne sait pas la filtrer
- Recherche : une source n'est jamais écartée pour un critère qu'elle ne sait pas appliquer, une ligne du résumé prévient que ses offres ne sont pas triées dessus
- Grades supérieurs : les titres « IP/AP » et « IP/IDIV » sont maintenant reconnus et masqués par défaut
- Fiche en modification : le bouton « Enregistrer la fiche » devient « Modifier la fiche », qui ne laisse plus croire à la création d'une nouvelle fiche

### En coulisses

- Les fiches lues pour filtrer sont lues en parallèle et gardées 30 jours dans `data/fiches.json` (hors export des données) : une même recherche est environ deux fois plus rapide la seconde fois

## [1.4.2] — 2026-10-15

### Corrections

- Lancement depuis un terminal : Ctrl+C n'interrompt plus le lanceur et n'affiche plus de trace d'erreur alors que Tamponné reste ouvert
- Aide : la rubrique « Grades supérieurs de la DGFiP » est resserrée, comme les autres rubriques

## [1.4.1] — 2026-10-15

### Corrections

- Aide : la rubrique « Grades supérieurs de la DGFiP » explique les sigles (IDIV, IP, AFIP, AFIPA) et pourquoi ces offres sont masquées par défaut

## [1.4.0] — 2026-10-15

### Nouveautés

- Réglages : nouvelle feuille « Maintenance » qui indique le nombre et la taille des exports de recherche, avec de quoi ouvrir leur dossier ou les supprimer tous (après confirmation)
- Réglages : la date de mise en cache de la liste des organisations s'affiche sous « Rafraîchir le cache »
- Journal `data/tamponne.log` : conservé d'un lancement à l'autre, avec l'heure et le détail de chaque erreur (source injoignable, mise à jour, sauvegarde…) ; archivé au-delà de 1 Mo, à joindre à un signalement
- Aide complète : recherche et registre, sources consultées (cases comprises par chaque site), fiches, suivi, réglages, raccourcis et emplacement des données
- Le bouton « Classer en profil » devient « Créer une fiche »
- Registre : le numéro des offres s'adapte à leur nombre (« 01 » à « 28 » au lieu de « 001 »)

### Corrections

- Les certificats HTTPS sont vérifiés par le système, comme le navigateur : cible l'erreur « certificate verify failed » de Passerelles sous Windows derrière un proxy d'entreprise
- Grades supérieurs : un titre qui commence par « Ip » suivi d'une minuscule n'est plus écarté à tort
- Aide corrigée (catégories, type de poste, mot-clé, clavier du suivi)

### En coulisses

- `src/` et `tests/` rangés par paquets (données, recherche, système, interface), avec un test qui fige les dépendances entre composants
- Nouvelle dépendance : `truststore`

## [1.3.4] — 2026-10-13

### Fiches détaillées (emploi-territorial, FHF, Passerelles)

- Les fiches gardent la mise en forme du site : retours à la ligne, paragraphes, listes à puces (compétences, grades recherchés…) au lieu d'un seul bloc de texte
- FHF : la date limite de candidature apparaît, et la date de publication n'est plus collée à son libellé
- FHF : les adresses e-mail de contact s'affichent en clair au lieu de « [email protected] »
- « Voir la copie archivée » et « Consulter en ligne » n'apparaissent plus quand ils ne mènent à rien

## [1.3.3] — 2026-10-13

### Corrections

- Les offres d'emploi-territorial, de FHF et de Passerelles suivies ou ouvertes en détail ont enfin leur fiche complète (description, dates, contact…) : seule choisirleservicepublic était lue jusqu'ici, les autres restaient vides
- « Vérifier les offres » reconnaît désormais une offre retirée sur toutes les sources (page introuvable, page « Offre dépubliée », retour à l'accueil de Passerelles), et plus seulement sur choisirleservicepublic
- Une source qui répond trop lentement ou dans un format imprévu est signalée comme indisponible au lieu de faire échouer toute la recherche
- L'export HTML porte un titre fidèle aux quatre sources

### Sécurité

- Le nom du PDF archivé ne peut plus sortir du dossier des archives, quelle que soit la référence donnée par un site
- Les mises à jour ne sont téléchargées que depuis le dépôt Codeberg de Tamponné, avec un délai d'attente
- Le message d'erreur du lancement Windows n'affiche plus l'identifiant ni le mot de passe éventuels du proxy, et le journal du lancement remplace le chemin du dossier personnel par `~`
- README : nouvelles sections « En cas de problème » et « Sécurité et confidentialité »

## [1.3.2] — 2026-10-12

### Plus rien de caché

- Réglages › Avis de mise à jour : quand Codeberg ne répond pas (connexion internet ou proxy), l'avis le dit, avec le détail de l'erreur, au lieu d'annoncer « rien de plus récent » ; le tampon « À jour » n'apparaît que si c'est confirmé, et « recherche d'une mise à jour… » s'affiche pendant la vérification
- Une mise à jour qui n'a pas pu être téléchargée l'annonce au lancement (avec le détail) au lieu de redémarrer en silence dans l'ancienne version ; elle n'est plus retentée en silence à chaque lancement et Réglages permet de réessayer
- Suivi : les offres que « Vérifier les offres » n'a pas pu consulter (site qui ne répond pas) sont signalées sous le titre, avec le détail de l'erreur

## [1.3.1] — 2026-10-12

### Mise à jour

- Si une mise à jour ne s'installe pas ou ne démarre pas, Tamponné revient tout seul à la version précédente : vos données restent intactes et un message explique ce qui s'est passé
- La mise à jour qui a échoué n'est plus retentée à chaque lancement : Réglages › Avis de mise à jour en donne la raison, et « Installer et redémarrer » permet de réessayer
- uv, le gestionnaire de Python de Tamponné, se met à jour de lui-même quand il est trop ancien pour la version de Python demandée, y compris derrière un proxy (cause du blocage de la 1.3.0 sous Windows)
- Le téléchargement de Python et des composants s'affiche au fil de l'eau, au lancement comme après une mise à jour (sous Windows, dans une fenêtre ouverte le temps du téléchargement) : plus d'attente devant un écran vide
- Les messages d'erreur au lancement disent quoi faire et donnent le détail technique de l'erreur ; le journal du dernier lancement est enregistré dans `data/journal_lancement.log`, à joindre à un signalement

## [1.3.0] — 2026-10-12

### Installation

- Tamponné fonctionne désormais avec Python 3.15 et PySide6 6.12 : au premier lancement après la mise à jour, la nouvelle version de Python et les composants sont téléchargés une fois

### Démarrage

- Ouverture plus rapide : les modules réseau et d'analyse des pages ne sont chargés qu'à la première recherche

## [1.2.3] — 2026-10-06

### Installation

- Le zip publié ne contient plus les fichiers de développement (tests, outils, maquette, captures, notes techniques) ; ils sont retirés des installations existantes au prochain lancement
- Les outils de développement (mypy, pytest) ne sont plus installés avec Tamponné et sont retirés des installations existantes
- À la fin de l'installation, un message invite à patienter pendant la première ouverture (Windows : la console reste ouverte quelques secondes)

### Démarrage

- La fenêtre s'ouvre sans attendre le site : la liste des organisations est chargée en arrière-plan quand elle est absente ou a plus de 7 jours, l'ancienne servant en attendant
- Tant que la liste n'est pas chargée, la ligne Organisations du formulaire l'indique (« chargement… ») et une recherche filtrée par organisation est refusée au lieu d'ignorer ce filtre
- Réglages › Classement : titre « Liste des organisations » au-dessus du bouton « Rafraîchir le cache »

## [1.2.2] — 2026-10-06

### Corrections

- Windows : derrière un proxy d'entreprise, le premier lancement télécharge Python et les composants au lieu d'échouer (« Hôte inconnu ») ; le proxy configuré dans Windows est détecté à chaque lancement et utilisé aussi pour les recherches et la mise à jour

## [1.2.1] — 2026-10-05

### Corrections

- Linux : lancé par double-clic (KDE, GNOME), le premier lancement s'ouvre dans un terminal pour montrer l'installation de uv et des composants ; en cas d'erreur, le terminal reste ouvert jusqu'à Entrée
- Sur un petit écran (portable), la fenêtre s'ouvre agrandie au lieu de déborder
- Windows : l'avertissement de sécurité ne s'affiche plus qu'au premier lancement (marque du Web retirée des fichiers de Tamponné)
- Windows : l'icône de Tamponné s'affiche dans la barre des tâches au lieu de celle de Python
- Windows : la console du lanceur se ferme une fois Tamponné ouvert (la fermer ne ferme plus l'application) ; les erreurs s'affichent dans une boîte de dialogue
- Créer, mettre à jour ou retirer le raccourci ne fige plus l'interface pendant quelques secondes (Windows)

## [1.2.0] — 2026-10-05

### Installation

- Plus rien à installer au préalable : télécharger le zip, le dézipper et double-cliquer sur `Tamponne.command` (macOS, Linux) ou `Tamponne.bat` (Windows)
- uv, puis Python et les composants, s'installent tout seuls au premier lancement, avec un message pendant le téléchargement
- En cas d'échec (pas de connexion…), un message en français s'affiche, y compris lancé depuis le raccourci
- Les anciens lanceurs `lancer.sh` et `lancer.bat` sont remplacés et retirés automatiquement

### Raccourci

- Tamponné peut s'ajouter au menu des applications : menu Démarrer (Windows), `~/Applications` (macOS, avec Spotlight et le Dock), menu des applications (Linux)
- Proposé une fois au premier lancement, puis géré dans Réglages › Raccourci
- Si le dossier de Tamponné a été déplacé, la mise à jour du raccourci est proposée au lancement

### Sauvegarde

- Réglages › Sauvegarde : export de toutes les données (fiches, dossiers suivis et leurs PDF, offres vues, réglages) dans un fichier zip
- Import d'une sauvegarde : remplace les données après confirmation, garde une copie des données d'avant, puis redémarre

### Icône

- Nouvelle icône : un T dans un tampon rond, aussi dans le Dock et la barre des tâches

### Maintenance

- La boucle de mise à jour et de redémarrage est désormais en Python (`src/lanceur.py`), testée
- README réécrit pour une installation sans terminal

## [1.1.0] — 2026-10-05

### Nouvelle interface

- Interface entièrement redessinée façon « dossier administratif » : chemise kraft, fiches bristol, registre des offres, dossiers tamponnés
- Bureau de jour et bureau de nuit, en suivant le système ou au choix dans Réglages
- Onglets Profils, Recherche, Suivi, Aide et Réglages, menus Fichier et Aide dans la fenêtre
- Contrastes vérifiés (WCAG AA), navigation au clavier, option « Réduire les animations »
- Typographie française soignée (espaces insécables avant la ponctuation double)

### Recherche

- Formulaire de demande regroupé par cases : catégorie, corps et grade, versant, poste, lieu, options
- Registre des offres : tri par colonne, filtre en direct, tampon « Nouveau » sur les offres jamais vues pour la fiche, filtre « Nouvelles seulement »
- Détail d'une offre consultable sans quitter le registre, suivi d'une offre en un clic (« Tamponner pour suivi »)
- L'export HTML résume les critères de la recherche affichée

### Fiches de recherche

- Une fiche modifiée garde son intitulé
- L'option « Grades supérieurs » est enregistrée avec la fiche et rappelée sur sa carte quand la catégorie A+ est concernée
- La duplication demande aussi l'intitulé de la copie

### Suivi de candidature

- Historique en tampons datés : un clic sur un tampon permet de modifier ou de supprimer l'événement
- Un même événement ne peut plus être ajouté deux fois à la même date
- La date et le type du prochain événement sont proposés d'après l'historique
- Réponse positive en vert, refus en rouge

### Réglages

- Avis de mise à jour avec notes de version, « Installer et redémarrer » ou « Au prochain lancement »
- Sources consultées, thème, réduction des animations, rafraîchissement du cache des organisations

### Corrections

- La catégorie « A+ (autres emplois fonctionnels) » n'était pas transmise aux sites et la recherche portait sur toutes les catégories
- Une recherche lancée depuis une fiche puis modifiée n'est plus comptée pour la fiche

### Mise à jour

- Les fichiers de l'ancienne interface sont retirés automatiquement au premier lancement ; vos données ne sont pas touchées
- Les mises à jour suivantes suppriment aussi les fichiers retirés d'une version à l'autre

### Maintenance

- Dépendances à jour

## [1.0.5] — 2026-10-03

### Fiabilité

- Réorganisation interne du moteur de recherche, sans changement visible : recherche, résultats et suivi de candidature fonctionnent comme avant
- Couverture de tests renforcée sur la recherche multi-source et le suivi d'offre

### Maintenance

- Outils de vérification du code mis à jour

## [1.0.4] — 2026-09-26

### Recherche

- Les 4 sources sont interrogées en même temps : une recherche complète est environ 3 fois plus rapide
- Progression plus lisible : pages chargées toutes sources confondues et nombre de sources terminées
- Tri des résultats en cliquant sur un en-tête de colonne (dates dans l'ordre chronologique)
- Nouveau champ « Filtrer les résultats… » pour affiner la liste sans relancer de recherche
- L'export HTML reprend exactement les offres affichées, dans l'ordre affiché

### Apparence

- Thème clair, en plus du thème sombre
- Choix du thème dans Paramètres, carte Apparence : automatique (suit le système), sombre ou clair
- En mode automatique, le thème change dès que le système bascule entre clair et sombre
- Rendu identique sur macOS, Windows et Linux
- Contrastes des textes vérifiés selon les normes d'accessibilité (WCAG AA)
- La puce verte de mise à jour s'affiche désormais sur le bouton Paramètres

### Suivi de candidature

- Liste plus fluide avec de nombreuses candidatures
- Nouveaux raccourcis : Entrée ouvre le détail, Suppr arrête le suivi, clic droit pour toutes les actions

### Corrections

- Titres des cartes de Paramètres et d'Aide qui étaient rognés
- Ligne sélectionnée plus lisible dans le tableau de résultats

## [1.0.3] — 2026-09-05

### Filtre grade

- Le filtre grade distingue désormais Catégorie, Corps et Grade — trois notions statutaires distinctes que le bouton unique « Grade(s) » confondait
- Nouveau sélecteur Corps / Grade (arbre avec recherche) à la place de la liste plate
- Nouveau corps « Adjoint administratif » (catégorie C), en plus d'« Attaché »
- Retrait du sous-titre « Catégorie(s) » redondant avec le titre de section « Catégorie »

### Aide

- Exemples de recherche reformatés en liste (champ → valeur) au lieu d'un paragraphe continu
- Terminologie mise à jour suite à la séparation Catégorie / Versant

## [1.0.2] — 2026-09-05

### Corrections

- Le bit exécutable de `lancer.sh` était perdu à chaque mise à jour automatique (permissions non conservées lors de l'extraction de l'archive) — corrigé, avec un contournement documenté dans le README pour une installation déjà touchée (`chmod +x lancer.sh`)

### Interface

- Bandeau de navigation plus compact, avec une taille minimale garantie
- Écran Sources fusionné dans Paramètres (carte en haut de l'écran)
- Aide déplacée en fin de bandeau
- Filtres Catégorie et Versant séparés en deux sections distinctes
- Sections du panneau de recherche toujours dépliées (plus de repli/dépli)
- Management et Télétravail regroupés sur la même ligne
- Localisation(s) et Organisation(s) côte à côte, qui repassent l'une sous l'autre si la fenêtre est trop étroite
- Boutons de sélection (Domaine, Localisation, Organisation, Grade) redimensionnés à leur contenu au lieu d'occuper toute la largeur du panneau
- Titres des cartes (Aide, Paramètres) mieux centrés sur leur filet
- La taille du texte respecte désormais les préférences d'affichage du système, au lieu d'une taille fixe
- Le panneau de filtres ne peut plus être réduit à zéro par erreur, et la fenêtre a une taille minimale

### Documentation

- Instructions d'installation d'uv séparées par système d'exploitation dans le README

## [1.0.1] — 2026-09-04

### Technique

- Migration vers Python 3.14

### Corrections

- Message d'erreur clair (au lieu d'un plantage) quand choisirleservicepublic.gouv.fr est indisponible

### Interface

- La carte de mise à jour de l'écran Paramètres est désormais toujours visible (version installée si à jour, version disponible sinon)

## [1.0.0] — 2026-09-04

Version initiale.

- Recherche multi-source : choisirleservicepublic.gouv.fr, emploi-territorial.fr, Passerelles/MEF, FHF
- Profils de recherche sauvegardés
- Suivi de candidature
- Mise à jour automatique

[1.0.5]: https://github.com/Sietch-Tabr/tamponne/compare/v1.0.4...v1.0.5
[1.0.4]: https://github.com/Sietch-Tabr/tamponne/compare/v1.0.3...v1.0.4
[1.0.3]: https://github.com/Sietch-Tabr/tamponne/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/Sietch-Tabr/tamponne/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/Sietch-Tabr/tamponne/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/Sietch-Tabr/tamponne/releases/tag/v1.0.0
