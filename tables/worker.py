"""Processus de lecture, Linux uniquement."""
import json
import resource
import sys
from .preprocess import Invalid, MAX_BYTES


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (25, 26))
    budget = 512 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (budget, budget))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    from .extractor import extract_pdf
    try:
        result = extract_pdf(sys.stdin.buffer.read(MAX_BYTES + 1), sys.argv[1])
    except Invalid as exc:
        result = {'error': str(exc)}
    except (MemoryError, RecursionError):
        result = {'error': 'Document trop complexe. Réduisez le nombre de pages.'}
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))


if __name__ == '__main__':
    main()
