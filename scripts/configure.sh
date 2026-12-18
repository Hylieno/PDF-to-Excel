#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then echo 'Usage : sh scripts/configure.sh pdf.exemple.fr' >&2; exit 2; fi
case "$1" in ''|*[!A-Za-z0-9.-]*|.*|*.) echo 'Nom DNS sans protocole attendu' >&2; exit 2;; esac
umask 077
set -C
secret=$(openssl rand -hex 32)
printf 'DOMAIN=%s\nAPP_PASSWORD=%s\n' "$1" "$secret" > .env
echo 'Configuration créée. Identifiant : admin. Mot de passe dans .env (ne pas publier).'
