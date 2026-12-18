import json
from pathlib import Path
import subprocess
import sys
from .preprocess import Invalid


def process(data, mode):
    try:
        job = subprocess.run([sys.executable, '-B', '-m', 'tables.worker', mode],
                             cwd=Path(__file__).resolve().parent.parent,
                             env={'LANG': 'C.UTF-8'}, input=data, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=35, check=False)
    except subprocess.TimeoutExpired as exc:
        raise Invalid('Délai de 35 s dépassé. Scindez le PDF.') from exc
    if job.returncode < 0:
        raise Invalid('Limite de ressources atteinte ou analyse interrompue.')
    if job.returncode:
        raise RuntimeError(f'Arrêt du processus PDF : {job.returncode}')
    report = json.loads(job.stdout)
    if 'error' in report:
        raise Invalid(report['error'])
    return report
