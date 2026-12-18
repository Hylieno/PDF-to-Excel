#!/bin/sh
set -eu
if [ "$#" -ne 2 ]; then echo 'Usage : sh scripts/send.sh https://pdf.exemple.fr exemple.pdf' >&2; exit 2; fi
case "$1" in https://*|http://127.0.0.1:*) ;; *) echo 'HTTPS obligatoire hors boucle locale' >&2; exit 2;; esac
[ -f "$2" ] || exit 2
curl --fail-with-body --silent --show-error --user admin -H 'X-PDF-Action: 1' -F 'file=@-;filename=document.pdf;type=application/pdf' -F 'mode=auto' "${1%/}/api/extractions" < "$2"
