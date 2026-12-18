"""PDF vectoriel de test avec deux grilles et une page vide."""
from pathlib import Path


def sample():
    ops = []
    for top, word in [(720, 'Paris'), (450, 'Lyon')]:
        for x in (60, 220, 380):
            ops.append(f'{x} {top} m {x} {top-90} l S')
        for y in range(top, top-91, -30):
            ops.append(f'60 {y} m 380 {y} l S')
        for i, row in enumerate([('Ville', 'Code'), (word, '0012'), ('Test', '=1+1')]):
            for j, text in enumerate(row):
                ops.append(f'BT /F1 12 Tf {70+160*j} {top-20-30*i} Td ({text}) Tj ET')
    stream = ('\n'.join(ops) + '\n').encode()
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Count 2 /Kids [3 0 R 6 0 R] >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               f'<< /Length {len(stream)} >>\nstream\n'.encode() + stream + b'endstream',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << >> >>']
    pdf = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n')
    xref = len(pdf)
    pdf.extend(b'xref\n0 7\n0000000000 65535 f \n')
    for offset in offsets:
        pdf.extend(f'{offset:010d} 00000 n \n'.encode())
    pdf.extend(f'trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(pdf)


if __name__ == '__main__':
    target = Path('exemple.pdf')
    with target.open('xb') as out:
        out.write(sample())
    print(target.resolve())
