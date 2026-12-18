from .preprocess import Invalid, validate_rows

TEXT = {'vertical_strategy': 'text', 'horizontal_strategy': 'text', 'min_words_vertical': 3}


def extract_pages(pages, mode):
    if not 1 <= len(pages) <= 100:
        raise Invalid('Le PDF doit contenir entre 1 et 100 pages.')
    found, issues = [], []
    cells = chars = candidates = 0

    def warn(page, table, message):
        issues.append({'page': page, 'candidate': table, 'reason': message})

    for number, page in enumerate(pages, 1):
        try:
            if not page.chars:
                warn(number, None, 'Aucun texte lisible. Page vide ou numérisée : OCR à effectuer avant import.')
                continue
            groups = []
            if mode != 'text':
                groups = [('lines', t) for t in page.find_tables()]
            if mode == 'text' or (not groups and mode == 'auto'):
                groups = [('text', t) for t in page.find_tables(TEXT)]
            if not groups:
                warn(number, None, 'Aucune table détectée. Essayez un autre mode.')
            candidates += len(groups)
            if candidates > 300:
                raise Invalid('Plus de 300 zones détectées. Scindez le document.')
            for index, (method, table) in enumerate(groups, 1):
                try:
                    rows = validate_rows(table.extract())
                except Invalid as exc:
                    warn(number, index, str(exc))
                    continue
                except (MemoryError, RecursionError):
                    raise
                except Exception:
                    warn(number, index, 'Lecture des cellules impossible.')
                    continue
                cells += len(rows) * len(rows[0])
                chars += sum(len(v) for row in rows for v in row)
                if cells > 100_000 or chars > 2_000_000:
                    raise Invalid('Trop de données. Scindez le PDF en plusieurs documents.')
                found.append({'id': len(found) + 1, 'page': number, 'candidate': index,
                              'method': method, 'rows': rows})
        except (Invalid, MemoryError, RecursionError):
            raise
        except Exception:
            warn(number, None, 'Échec de lecture de cette page.')
        finally:
            page.close()
    return {'pages': len(pages), 'tables': found, 'issues': issues}


def extract_pdf(data, mode):
    import io
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if pdf.doc.encryption is not None:
                raise Invalid('PDF chiffré : déverrouillez-le avant import.')
            return extract_pages(pdf.pages, mode)
    except PDFPasswordIncorrect as exc:
        raise Invalid('PDF protégé par mot de passe.') from exc
    except (Invalid, MemoryError, RecursionError):
        raise
    except Exception as exc:
        raise Invalid('Structure PDF illisible ou non prise en charge.') from exc
