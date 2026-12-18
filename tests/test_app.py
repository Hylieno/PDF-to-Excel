import io
import json
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from werkzeug.datastructures import Authorization
from app import create_app
from tests.sample import sample


class Api(unittest.TestCase):
    def setUp(self):
        secret = 'x' * 32
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = create_app({'TESTING':True, 'DATA_DIR':temp.name, 'PASSWORD':secret})
        self.client = self.app.test_client()
        auth = Authorization('basic', {'username':'admin', 'password':secret}).to_header()
        self.headers = {'Authorization':auth, 'X-PDF-Action':'1'}

    def post(self, data, name='Fiche A.pdf', mime='application/pdf'):
        return self.client.post('/api/extractions', headers=self.headers,
                                data={'file':(io.BytesIO(data), name, mime)})

    def get(self, path):
        return self.client.get(path, headers=self.headers)

    def test_interface(self):
        response = self.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="file"', response.data)
        self.assertIn(b'id="results"', response.data)
        self.assertIn('no-store', response.headers['Cache-Control'])
        with self.get('/static/app.js') as js:
            self.assertIn(b't.preview', js.data)
            self.assertNotIn(b'innerHTML', js.data)

    def test_auth(self):
        for path in ['/', '/api/extractions/test/all.json']:
            self.assertEqual(self.client.get(path).status_code, 401)
        headers = {'Authorization':self.headers['Authorization']}
        self.assertEqual(self.client.post('/api/extractions', headers=headers).status_code, 403)

    def test_rejections(self):
        with patch.object(self.app.extensions['store'], 'save') as save:
            self.assertEqual(self.post(b'hello').status_code, 400)
            self.assertEqual(self.post(sample(), 'test.exe').status_code, 400)
            self.assertEqual(self.post(sample(), mime='text/html').status_code, 400)
            self.assertEqual(self.post(b'%PDF-1.4\nnot a document\n%%EOF').status_code, 422)
            self.assertEqual(self.post(b'x' * (11 * 1024 * 1024)).status_code, 413)
            save.assert_not_called()

    def test_no_tables(self):
        report = {'tables':[], 'pages':1, 'issues':[{'page':1,'candidate':None,'reason':'Vide'}]}
        with patch('app.process', return_value=report):
            res = self.post(sample())
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json['issues'], report['issues'])
        self.assertNotIn('id', res.json)

    def test_roundtrip(self):
        response = self.post(sample())
        self.assertEqual(response.status_code, 201, response.data)
        info = response.json
        path = '/api/extractions/' + info['id']
        self.assertEqual(self.get(path).json['tables'][1]['preview'][1], ['Lyon', '0012'])
        self.assertEqual(self.app.extensions['store'].get(info['id'])['pages'], 2)
        csv = self.get(info['tables'][0]['csv'])
        self.assertIn('extraction_fiche_a_001.csv', csv.headers['Content-Disposition'])
        self.assertIn(b"'=1+1", csv.data)
        self.assertEqual(self.get(path + '/0.csv').status_code, 404)
        links = info['downloads']
        raw = json.loads(self.get(links['json']).data)
        self.assertEqual(raw['tables'][0]['rows'][2][1], '=1+1')
        with ZipFile(io.BytesIO(self.get(links['zip']).data)) as z:
            self.assertEqual(len(z.namelist()), 2)
        with ZipFile(io.BytesIO(self.get(links['xlsx']).data)) as z:
            self.assertIn('xl/worksheets/sheet2.xml', z.namelist())
            self.assertNotIn(b'<f>', z.read('xl/worksheets/sheet1.xml'))
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 204)
        self.assertEqual(self.get(links['json']).status_code, 404)
