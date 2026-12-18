import re
import unicodedata

MAX_BYTES = 10 * 1024 * 1024
MODES = ('auto', 'lines', 'text')


class Invalid(ValueError):
    pass


def check_upload(name, mime, data, mode):
    if mode not in MODES:
        raise Invalid('Mode attendu : auto, lines ou text.')
    if not name or len(name) > 255 or any(x in name for x in ('/', '\\', '\x00')):
        raise Invalid('Nom de fichier invalide.')
    if not name.lower().endswith('.pdf') or mime not in ('application/pdf', 'application/octet-stream'):
        raise Invalid('Sélectionnez un fichier .pdf de type PDF.')
    if not 0 < len(data) <= MAX_BYTES:
        raise Invalid('Fichier vide ou supérieur à 10 Mio.')
    if not re.match(rb'%PDF-(?:1\.[0-7]|2\.0)(?:\r|\n)', data) or not data.rstrip().endswith(b'%%EOF'):
        raise Invalid('En-tête ou fin de PDF invalide. Vérifiez le fichier.')
    stem = unicodedata.normalize('NFKD', name[:-4]).encode('ascii', 'ignore').decode()
    return re.sub('[^A-Za-z0-9]+', '_', stem).strip('_')[:64].lower() or 'fichier'


def validate_rows(raw):
    if not raw or not all(isinstance(r, (list, tuple)) for r in raw):
        raise Invalid('Aucune ligne lisible.')
    width = max(map(len, raw))
    if not 2 <= width <= 256 or width * len(raw) > 100_000:
        raise Invalid('Dimensions hors limites : 2 à 256 colonnes, 100 000 cellules maximum.')
    result = []
    for source in raw:
        row = []
        for cell in source:
            if cell is not None and not isinstance(cell, str):
                raise Invalid('Type de cellule non reconnu.')
            value = (cell or '').replace('\r\n', '\n').replace('\r', '\n').strip()
            if len(value.encode('utf-16-le')) > 65534 or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', value):
                raise Invalid('Texte incompatible avec Excel ou trop long.')
            row.append(value)
        if any(row):
            result.append(row + [''] * (width - len(row)))
    if len(result) < 2 or sum(any(col) for col in zip(*result)) < 2:
        raise Invalid('Moins de deux lignes ou colonnes renseignées.')
    return result
