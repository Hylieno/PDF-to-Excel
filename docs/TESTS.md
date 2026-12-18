# Recette

Depuis la racine, sous Linux avec les dépendances : `sh scripts/check.sh`. Le Dockerfile exécute aussi les tests Python pendant la construction. Ils ne constituent pas une certification de sécurité.

- `tests/sample.py` génère en mémoire un PDF 1.4 à deux pages, dont une vide, avec deux grilles indépendantes. `python -m tests.sample` en écrit une copie `exemple.pdf` et refuse d'écraser une copie existante.
- `tests/test_core.py` : normalisation, dimensions, sécurité des cellules CSV, noms dans le ZIP, quota, expiration, lecture réelle avec pdfplumber et récupération partielle avec objets de test.
- `tests/test_app.py` : client HTTP de test Flask, authentification, en-tête anti-requête intersite, PDF falsifié, taille, stockage, aperçu, ZIP, classeur, JSON et suppression. Il vérifie les ressources HTML/JS sans exécuter le navigateur.

## Test manuel du navigateur (Firefox et Chromium)

1. Ouvrir une fenêtre privée. Annuler la demande d'identifiants : aucune donnée ne doit être retournée. Recharger et se connecter.
2. Déposer `exemple.pdf` en mode automatique. Vérifier les états de chargement, deux tables de 3 lignes × 2 colonnes, les codes `0012`, Paris, Lyon, et une alerte pour la page 2, sans fausse table vide.
3. Télécharger les quatre formats. Le premier CSV doit être nommé `extraction_exemple_001.csv`. Le ZIP contient deux CSV. Dans Excel vérifier deux feuilles, `0012` conservé et `=1+1` affiché comme texte sans calcul. Dans le JSON vérifier `issues` et `rows`.
4. Copier un lien de téléchargement. Utiliser Supprimer puis rouvrir ce lien : HTTP 404. Refaire une extraction et tester l'expiration après une heure.
5. Importer un texte renommé `.pdf`, puis un PDF scanné sans couche texte : afficher les motifs et aucun bouton d'export pour ces documents. Vérifier le clavier et la mise en page à 375 px.
6. Essayer des PDF métier anonymisés avec et sans bordures. Comparer manuellement nombres de lignes et colonnes, montants et références à la source. Ne pas se fier au nombre de zones détectées pour certifier l'exhaustivité.
