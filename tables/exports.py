import csv
import io
import json
import zipfile


def csv_value(value):
    probe = value.lstrip(' \t\r\n\ufeff\u200b\u00a0')
    if probe.startswith(('=', '+', '-', '@', '＝', '＋', '－', '＠')) or value.startswith(('\t', '\r', '\n')):
        return "'" + value
    return value


def csv_bytes(rows):
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, delimiter=';', quoting=csv.QUOTE_ALL)
    for row in rows:
        writer.writerow([csv_value(v) for v in row])
    return buf.getvalue().encode('utf-8-sig')


def csv_name(report, table):
    return f"extraction_{report['name']}_{table['id']:03d}.csv"


def archive(report):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for table in report['tables']:
            bundle.writestr(csv_name(report, table), csv_bytes(table['rows']))
    return out.getvalue()


def workbook(report):
    import xlsxwriter
    out = io.BytesIO()
    with xlsxwriter.Workbook(out, {'in_memory': True, 'strings_to_urls': False, 'strings_to_formulas': False}) as book:
        style = book.add_format({'bold': True, 'font_color': '#ffffff', 'bg_color': '#145C53'})
        for table in report['tables']:
            sheet = book.add_worksheet(f"T{table['id']:03d} - p{table['page']}")
            sheet.freeze_panes(1, 0)
            sheet.set_column(0, len(table['rows'][0]) - 1, 22)
            for r, row in enumerate(table['rows']):
                for c, value in enumerate(row):
                    if sheet.write_string(r, c, value, style if r == 0 else None) != 0:
                        raise ValueError('Cellule non représentable')
    return out.getvalue()


def as_json(report):
    return json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
