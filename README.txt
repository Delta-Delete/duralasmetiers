Tout le site fonctionne à base d’iframes pour les tableaux. Voici les trois formats possibles :

embed :

Prend toute la taille qu’il veut grâce au JS du forum. Même si une dimension est indiquée dans l’iframe, elle n’est pas respectée. C’est le format le plus utilisé actuellement sur le site.

Ex. :
<iframe src="https://delta-delete.github.io/duralasmetiers/embed.html?page=Fusion/FusionCrafts.html" style="width:100%;height:120px;border:none;"></iframe>

embed scroll :

Force une fenêtre à avoir une dimension précise et ajoute un scroll, malgré le JS du site. En revanche, cela n’impose pas de redimensionnement aux posts. Si le post est long, cela peut donc créer des trous.

Ex. :
<iframe src="https://delta-delete.github.io/duralasmetiers/embed-scroll.html?page=Fusion/FusionCrafts.html" style="width:100%;height:800px;border:none;"></iframe>

fitmax :

Prend en compte la hauteur indiquée non pas dans height (comme height:800), mais dans max=800. Ainsi, le redimensionnement est bien effectué, la taille respecte la hauteur maximale imposée, tout en conservant un scroll. C’est donc le format hybride.

Ex. :
<iframe src="https://delta-delete.github.io/duralasmetiers/embed-fitmax.html?page=Fusion/FusionCrafts.html&max=800" style="width:100%;height:120px;border:none;"></iframe>

Enfin, particularité importante : pour afficher une seule donnée, ou plusieurs, parmi un tableau comme celui de la chasse qui contient 5 créatures, on écrit après le .html pour indiquer la clé à utiliser (key), telle qu’elle est inscrite dans le document sur GitHub.
Ici, dans l’exemple, sanglier, ce qui donne %3Fres%3Dsanglier.

Tableau entier :
<iframe src="https://delta-delete.github.io/duralasmetiers/embed.html?page=Chasse/CRessources.html" style="width:100%;height:120px;border:none;"></iframe>

Morceau de tableau :
<iframe src="https://delta-delete.github.io/duralasmetiers/embed.html?page=Chasse/CRessources.html%3Fres%3Dsanglier" style="width:100%;height:120px;border:none;"></iframe>

Les images ne doivent pas dépasser 400 ko afin de garantir une lecture rapide. Si vous les modifiez, veillez à respecter les dimensions ci-dessous pour conserver un affichage propre et rapide des documents :

Template "craft"
Fond global : 1400 x 1800
Bannière : 1280 x 480
Icônes de slots : 128 x 128

Template "récolte"
Fond global : 1400 x 1800
Image gauche : 600 x 800
Icônes de slots : 128 x 128

Poids conseillés
Fond global : 200 à 350 ko
Bannière : 150 à 300 ko
Grande image : 100 à 220 ko
Icônes : 20 à 60 ko

Formats
JPG ou WebP pour les fonds, bannières et grandes images. Le PNG a été utilisé jusqu’à présent.
PNG uniquement lorsqu’une transparence est nécessaire, comme pour les icônes.

Maintenance de la V1.1

Les liens du forum ne changent pas. Les trois pages embed utilisent embed-common.js.
Le journal et l’atelier des portraits chargent leurs propres modules à la demande.
L’annuaire reste dans liste_membres.html. Les pages qui contiennent des mentions
chargent mentions-autolink.js. Les pages de récolte conservent leurs données dans
le bloc JSON « ressources-data ». Le rendu commun est dans metiers-ressources.js.

Mise à jour des données et du cache

Pour modifier une recette, une quête ou une ressource, éditer le fichier du métier.
Lors du chargement d’une iframe, la date Last-Modified du manifeste version.json
est intégrée à la version si l’hébergeur la fournit. Sur un hébergement qui ne la
renouvelle pas, incrémenter la valeur de version.json. Les URL directes des
pages HTML restent soumises au cache HTTP normal de l’hébergeur.

Après une modification de JavaScript ou de CSS, lancer la commande suivante
depuis la racine du dépôt puis inclure les fichiers actualisés dans le même commit.
Les URL des dépendances reprennent une empreinte de leur contenu.

    python3 tools/cache.py

Contrôles avant publication (Python 3.10+)

    python3 tools/cache.py --check
    python3 tools/validate.py

Le validateur vérifie les recettes, les quêtes, les ressources, les profils et les
liens locaux. Il signale les anomalies héritées du dépôt d9d4be9 et renvoie un
code d’erreur pour les nouvelles. Il ne consulte pas le forum et ne vérifie pas
l’exactitude des règles du jeu. Après correction d’une anomalie, retirer son
exception de KNOWN pour détecter son éventuel retour.

Tests dans Chromium

    python3 -m pip install playwright
    python3 -m playwright install chromium
    python3 tools/embeds.py
    git worktree add --detach ../metiers-reference d9d4be9cc08d2bbe65b2a985c62de138a6408218
    python3 tools/compare.py ../metiers-reference

Le test des iframes simule le parent du forum. Le comparateur vérifie les liens et
les pixels à 360 et 580 px, volets fermés puis ouverts. Il accepte un autre dossier
de référence pour les prochaines versions. Les différences de contenu volontaires
apparaissent aussi dans les résultats. Par défaut, la police de secours est utilisée
hors ligne. Pour utiliser Philosopher, ajouter --fonts suivi du chemin du répertoire
contenant philo-400.ttf et philo-700.ttf.

Retour à la version précédente

La branche sauvegarde-metiers-2026-12-29-d9d4be9 conserve l’état complet avant la
V1.1. Si la V1.1 est encore le dernier commit de main, vérifier le journal Git et
appliquer git revert sur ce commit depuis une copie propre de main, puis publier
le commit inverse. Si d’autres changements sont intervenus, préserver ces changements
en vérifiant le diff et les éventuels conflits avant publication. Ne pas réinitialiser
de force la branche principale. Après publication, contrôler la forge et la chasse
sur le forum, y compris les volets et les liens des membres.
