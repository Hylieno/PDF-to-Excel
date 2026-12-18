import csv
import io
import tempfile
import unittest
from unittest.mock import Mock
from zipfile import ZipFile
from tables.exports import csv_bytes, archive
from tables.extractor import extract_pdf, extract_pages
from tables.preprocess import Invalid, check_upload, validate_rows
from tables.storage import LocalStore, StoreFull
from tests.sample import sample


class Core(unittest.TestCase):
    def test_upload(self):
        self.assertEqual(check_upload('Été 01.PDF', 'application/pdf', sample(), 'auto'), 'ete_01')

    def test_reject(self):
        for name in ['../x.pdf', 'x.exe', 'x.pdf.exe', 'C:\\x.pdf']:
            with self.assertRaises(Invalid):
                check_upload(name, 'application/pdf', sample(), 'auto')
        with self.assertRaises(Invalid):
            check_upload('x.pdf', 'application/pdf', b'notpdf', 'auto')

    def test_rows(self):
        self.assertEqual(validate_rows([['a', 'b'], [None, ''], [' c ']]), [['a', 'b'], ['c', '']])

    def test_invalid(self):
        for rows in [[], [['x', 'y']], [['a', ''], ['b', None]], [['a', 'b'], ['a', 'x'*32768]]]:
            with self.assertRaises(Invalid):
                validate_rows(rows)

    def test_csv(self):
        a = csv_bytes([['=1+1', 'a;b', 'é']]).decode('utf-8-sig')
        self.assertEqual(next(csv.reader(io.StringIO(a), delimiter=';')), ["'=1+1", 'a;b', 'é'])

    def test_archive(self):
        doc = {'name':'a', 'tables':[{'id':i, 'rows':[['x','y']]} for i in (1,2)]}
        with ZipFile(io.BytesIO(archive(doc))) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.namelist(), ['extraction_a_001.csv', 'extraction_a_002.csv'])

    def test_store(self):
        with tempfile.TemporaryDirectory() as d:
            s = LocalStore(d)
            key, _ = s.save({'a':1})
            self.assertEqual(s.get(key), {'a':1})
            s.delete(key)
            self.assertIsNone(s.get(key))

    def test_expiry(self):
        with tempfile.TemporaryDirectory() as d:
            s = LocalStore(d, ttl=0)
            key, _ = s.save({'a':1})
            self.assertIsNone(s.get(key))
            self.assertEqual(s.purge(), 1)

    def test_quota(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(StoreFull):
                LocalStore(d, quota=2).save({'a':1})

    def test_real_pdf(self):
        report = extract_pdf(sample(), 'auto')
        self.assertEqual(report['pages'], 2)
        self.assertEqual([t['rows'][1][0] for t in report['tables']], ['Paris', 'Lyon'])
        self.assertEqual(report['issues'][0]['page'], 2)

    def test_partial_text_recovery(self):
        page, good, bad = Mock(), Mock(), Mock()
        page.chars = [1]
        page.find_tables.side_effect = [[], [bad, good]]
        bad.extract.return_value = [['Only']]
        good.extract.return_value = [['City','Code'], ['Paris','12']]
        report = extract_pages([page], 'auto')
        self.assertEqual(report['issues'][0]['candidate'], 1)
        self.assertEqual(report['tables'][0]['method'], 'text')
        page.close.assert_called_once()
