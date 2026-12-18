# PDF-to-Excel

**Grille** est une application web francophone pour un VPS Linux et un utilisateur ou groupe de confiance. Flask reçoit un fichier à la fois ; pdfplumber recherche plusieurs tableaux par page. Les données validées sont enregistrées localement dans SQLite, puis converties à la demande. Aucun service cloud, aucune clé API, aucun Node.js requis pour le serveur.

## 1. Démarrage rapide local avec Docker

Depuis la racine du dépôt, avec Docker, un shell et OpenSSL :

```sh
docker build --pull -t grille-local .
export APP_PASSWORD="$(openssl rand -hex 32)"
printf 'Utilisateur : admin\nMot de passe local : %s\n' "$APP_PASSWORD"
docker run --rm -p 127.0.0.1:8000:8000 -e APP_PASSWORD grille-local
```

Ouvrir http://127.0.0.1:8000 et utiliser `admin`. Le build lance les tests Python. Ce lancement local est jetable : le conteneur supprimé emporte sa base. Ne pas remplacer l'adresse locale par une adresse publique. Ne pas afficher le secret dans des journaux partagés.

Pour produire un PDF d'essai sans dépendances depuis un autre terminal : `python3 -m tests.sample`. À défaut de Python local : `docker run --rm grille-local python -c 'from tests.sample import sample; import sys; sys.stdout.buffer.write(sample())' > exemple.pdf` (ne pas écraser un document existant).

## 2. Déploiement du VPS en HTTPS

1. Utiliser un VPS Linux avec Docker Engine + plugin Compose v2, OpenSSL, DNS et accès administrateur. Prévoir environ 2 Gio de RAM ou plus pour la configuration fournie ; ajuster après mesure. Faire pointer votre nom DNS vers le VPS. Vérifier aussi l'adresse IPv6 si un AAAA existe. Libérer puis autoriser les ports TCP 80 et 443 ; garder SSH restreint et ne pas exposer 8000. La configuration suppose un domaine dédié à la racine `/`.
2. Cloner le projet dans un dossier privé. Remplacer `pdf.votre-domaine.fr` par le vrai nom, sans protocole. Ne jamais partager `.env`.

```sh
git clone --branch dev https://github.com/Hylieno/PDF-to-Excel.git
cd PDF-to-Excel
sh scripts/configure.sh pdf.votre-domaine.fr
docker compose config --quiet
docker compose build --pull
docker compose up -d
docker compose ps
docker compose logs --tail=60 proxy app
```

3. Le script initialise `.env` (mode privé, refus d'écrasement), `DOMAIN` et `APP_PASSWORD` aléatoire. Noter le mot de passe dans un gestionnaire de secrets. Caddy obtient le certificat et redirige HTTP vers HTTPS. Consulter directement `https://pdf.votre-domaine.fr`, utilisateur `admin`. Tester `curl -I https://pdf.votre-domaine.fr/` : attendre `401` sans identifiants. Suivre [la recette](docs/TESTS.md) avant usage réel.
4. Arrêt : `docker compose down` conserve les volumes. Ne pas utiliser `down -v` sauf volonté de supprimer certificats et résultats. Rotation : changer `APP_PASSWORD` dans `.env`, puis `docker compose up -d --force-recreate app`. Pour les mises à jour : tester sur une instance de préparation, `docker compose pull proxy`, `docker compose build --pull --no-cache`, puis `docker compose up -d`. Noter les versions réellement installées via `docker compose exec -T app python -m pip freeze` ; les plages de versions ne sont pas un verrouillage reproductible. Auditer régulièrement les dépendances et conserver l'image précédente pour un retour arrière.

## 3. Développement sans conteneur

Cible : Linux Python 3.12, module standard `resource` nécessaire. Utiliser Docker sous macOS/Windows. Depuis la racine :

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
sh scripts/check.sh
export APP_PASSWORD="$(openssl rand -hex 32)"
printf '%s\n' "$APP_PASSWORD"
gunicorn -b 127.0.0.1:8000 -w 2 --timeout 65 'app:create_app()'
```

En dehors de Compose, la purge est déclenchée à la prochaine sauvegarde réussie. Programmer aussi `flask --app app purge` toutes les cinq minutes avec les mêmes variables et le même environnement, ou lancer `DATA_DIR="$PWD/instance" python -m tables.storage` dans un autre terminal. Par défaut hors Docker : `instance/results.sqlite3`.

## 4. Architecture

| Chemin | Responsabilité |
|---|---|
| `templates/index.html`, `static/style.css` | formulaire, dépôt, aperçu et affichage adaptatif |
| `static/app.js` | envoi multipart, progression, messages, liens et suppression ; texte inséré via textContent |
| `app.py` | application Flask, authentification, routes HTTP, erreurs et en-têtes |
| `tables/preprocess.py` | contrôle du fichier, nettoyage du nom et validation des lignes |
| `tables/processing.py`, `tables/worker.py` | processus Linux séparé, limites CPU/mémoire/temps |
| `tables/extractor.py` | lecture du PDF, détection et rapport page/zone |
| `tables/storage.py` | contrat local `save(report) → (clé, expiration)`, `get(clé)`, `delete(clé)`, `purge()` |
| `tables/exports.py` | CSV individuel, ZIP, XLSX et JSON en mémoire |
| `scripts/` | configuration, tests et envoi HTTP par curl |
| `tests/`, `docs/TESTS.md` | exemple reproductible, tests unitaires, intégration et vérifications visuelles |
| `Dockerfile`, `compose.yaml`, `Caddyfile` | Gunicorn, volumes privés, service de purge et HTTPS |

Pour S3 ou Firebase : remplacer `LocalStore` dans `create_app` par un adaptateur de même contrat. Garder les objets privés, imposer l'expiration à la lecture et une règle de cycle de vie. Aucun connecteur externe n'est activé ici.

## 5. API

Toutes les routes nécessitent HTTP Basic `admin` et le mot de passe du serveur. Envoyer `X-PDF-Action: 1` pour POST et DELETE. Aucun partage CORS. Les exemples curl demandent le mot de passe sans l'inscrire dans l'historique.

```sh
BASE=https://pdf.votre-domaine.fr
curl -u admin -H 'X-PDF-Action: 1' -F 'file=@exemple.pdf;type=application/pdf' -F mode=auto "$BASE/api/extractions"
# Alternative : sh scripts/send.sh "$BASE" exemple.pdf (nom générique document.pdf)
# Remplacer la valeur suivante par le champ id renvoyé :
ID=identifiant_retourne
curl -u admin "$BASE/api/extractions/$ID"
curl -f -u admin "$BASE/api/extractions/$ID/all.xlsx" -o resultat.xlsx
curl -u admin -X DELETE -H 'X-PDF-Action: 1' "$BASE/api/extractions/$ID"
```

- `POST /api/extractions` : multipart `file` et mode `auto` (défaut), `lines` ou `text`. Succès 201, y compris partiel : `id`, `expires_at` (secondes Unix), `pages`, `tables` (identifiant, page, zone, méthode, dimensions, aperçu, chemin CSV), `issues` et liens `downloads`.
- `GET /api/extractions/{id}` : résumé sans date d'expiration. `GET /api/extractions/{id}/{n}.csv` : table n, à partir de 1. `GET /api/extractions/{id}/all.xlsx`, `all.json` ou `all.zip` : classeur avec une feuille par table, rapport avec les lignes complètes ou tous les CSV. Liens relatifs à la racine. `DELETE /api/extractions/{id}` : 204, idempotent.
- Erreurs : 400 dépôt invalide, 401 authentification, 403 en-tête manquant, 404 inconnu/expiré, 413 taille, 422 document illisible ou aucun résultat (avec `issues` si disponibles), 503 base indisponible, 507 quota. Un échec complet n'est pas enregistré. Les réponses du proxy peuvent différer des réponses JSON de Flask.

## 6. Formats, limites et confidentialité

Un PDF n'est pas une base de données et ne définit pas un schéma universel « PDF-to-CSV ». Exporter d'abord les rapports LibreOffice Base `.odb` en PDF avec texte sélectionnable. Pas d'OCR, pas de déchiffrement, pas de fusion des tableaux entre pages. Une page sans texte ou sans zone identifiable est signalée ; une table jamais détectée ne peut pas être inventoriée. `auto` cherche les bordures puis les alignements seulement si aucune grille n'est détectée sur la page. Essayer `text` séparément sur les pages mixtes ; ce mode peut confondre du texte avec un tableau. Vérifier les cellules fusionnées et les valeurs critiques dans l'original.

Limites : 10 Mio, 100 pages, 300 zones, 256 colonnes, 100 000 cellules et 2 millions de caractères par document. Une table doit avoir au moins deux lignes et deux colonnes renseignées. Retrait des lignes entièrement vides, espaces externes supprimés, lignes complétées avec des cellules vides. Pas d'inférence numérique ni de suppression de la première ligne. CSV UTF-8 avec BOM, séparateur point-virgule, guillemets, apostrophe préfixée aux formules potentielles (y compris nombres signés) ; utiliser XLSX pour préserver les codes et les valeurs comme texte. Le JSON garde les valeurs normalisées non préfixées. Ne pas les évaluer comme formules.

Le fichier PDF n'est pas archivé. Pendant l'envoi, Flask peut utiliser des fichiers temporaires ; Compose place `/tmp` en mémoire. SQLite contient le nom normalisé et les résultats en clair, volume privé, plafond logique 128 Mio. Identifiants aléatoires de 192 bits ; lecture refusée après une heure, nettoyage toutes les cinq minutes sous Compose. La suppression ne garantit pas l'effacement des sauvegardes, des téléchargements ni des instantanés du VPS. Chiffrer le stockage et exclure cette base des sauvegardes si nécessaire.

Une seule identité partagée : pas de cloisonnement entre utilisateurs qui connaissent le lien et le mot de passe. Le navigateur peut mémoriser Basic ; utiliser une session privée sur machine partagée. Ne pas diffuser les liens. Pas de liste globale des documents. Le processus d'analyse a des limites (25 s CPU, 35 s réelles, 512 Mio d'espace virtuel), mais n'est pas une sandbox complète. Les vérifications de type et la lecture structurelle ne sont pas un antivirus. Pour un service ouvert à des tiers non fiables, ajouter isolation forte du parseur, filtrage/limitation des requêtes par IP, identité et droits par utilisateur, supervision et file de travaux. Conçu ici pour une utilisation privée à faible concurrence sur une URL publique.

Documentation : [pdfplumber](https://github.com/jsvine/pdfplumber#extracting-tables), [Flask](https://flask.palletsprojects.com/), [XlsxWriter](https://xlsxwriter.readthedocs.io/), [Gunicorn](https://gunicorn.org/), [Docker Compose](https://docs.docker.com/compose/), [Caddy HTTPS](https://caddyserver.com/docs/automatic-https).
