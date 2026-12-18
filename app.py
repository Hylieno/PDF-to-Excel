import hmac
import io
import os
import sqlite3
from flask import Flask, abort, jsonify, render_template, request, send_file
from werkzeug.exceptions import HTTPException
from tables import exports
from tables.preprocess import MAX_BYTES, Invalid, check_upload
from tables.processing import process
from tables.storage import LocalStore, StoreFull


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(PASSWORD=os.getenv('APP_PASSWORD', ''), DATA_DIR=os.getenv('DATA_DIR', app.instance_path),
                            MAX_CONTENT_LENGTH=MAX_BYTES + 65536, MAX_FORM_PARTS=3, MAX_FORM_MEMORY_SIZE=512000)
    if config:
        app.config.update(config)
    password = app.config['PASSWORD'].encode()
    if len(password) < 20:
        raise RuntimeError('Définissez APP_PASSWORD avec au moins 20 octets aléatoires.')
    store = LocalStore(app.config['DATA_DIR'])
    app.extensions['store'] = store

    @app.before_request
    def protect():
        auth = request.authorization
        if (not auth or auth.type != 'basic' or auth.username != 'admin'
                or not hmac.compare_digest((auth.password or '').encode(), password)):
            return jsonify(error='Authentification requise.'), 401, {'WWW-Authenticate': 'Basic realm="Tables PDF", charset="UTF-8"'}
        if request.method in ('POST', 'DELETE') and request.headers.get('X-PDF-Action') != '1':
            abort(403, 'En-tête X-PDF-Action requis.')

    @app.after_request
    def secure(res):
        res.headers.update({'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                            'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
                            'Cross-Origin-Resource-Policy': 'same-origin',
                            'Content-Security-Policy': "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"})
        return res

    @app.errorhandler(HTTPException)
    def http_error(exc):
        message = {413: 'Le fichier dépasse la limite de 10 Mio.', 404: 'Résultat absent ou expiré.',
                   400: 'Requête invalide.', 405: 'Méthode non autorisée.'}.get(exc.code, exc.description)
        return jsonify(error=message), exc.code

    @app.errorhandler(StoreFull)
    def quota(exc):
        return jsonify(error='Stockage saturé. Supprimez un résultat ou réessayez après expiration.'), 507

    @app.errorhandler(sqlite3.Error)
    def storage_error(exc):
        app.logger.error('Erreur SQLite : %s', type(exc).__name__)
        return jsonify(error='Stockage temporairement indisponible.'), 503

    @app.errorhandler(Exception)
    def unknown(exc):
        app.logger.error('Erreur interne : %s', type(exc).__name__)
        return jsonify(error='Erreur interne. Réessayez ou contactez l’administrateur.'), 500

    @app.get('/')
    def index():
        return render_template('index.html')

    @app.post('/api/extractions')
    def upload():
        files = list(request.files.items(multi=True))
        if len(files) != 1 or files[0][0] != 'file':
            return jsonify(error='Un seul fichier est attendu dans le champ file.'), 400
        source = files[0][1]
        data = source.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            abort(413)
        mode = request.form.get('mode', 'auto')
        try:
            name = check_upload(source.filename, source.mimetype, data, mode)
        except Invalid as exc:
            return jsonify(error=str(exc)), 400
        try:
            report = process(data, mode)
        except Invalid as exc:
            return jsonify(error=str(exc)), 422
        if not report['tables']:
            return jsonify(error='Aucune table exploitable.', **report), 422
        report.update(name=name, mode=mode)
        key, expiry = store.save(report)
        return jsonify({**summary(key, report), 'expires_at': expiry}), 201

    def summary(key, report):
        base = '/api/extractions/' + key
        items = []
        for t in report['tables']:
            rows = t['rows']
            items.append({'id': t['id'], 'page': t['page'], 'candidate': t['candidate'], 'method': t['method'],
                          'height': len(rows), 'width': len(rows[0]), 'preview': [[v[:120] for v in row[:8]] for row in rows[:5]],
                          'csv': f"{base}/{t['id']}.csv"})
        return {'id': key, 'pages': report['pages'], 'name': report['name'], 'tables': items,
                'issues': report['issues'], 'downloads': {ext: f'{base}/all.{ext}' for ext in ('xlsx', 'json', 'zip')}}

    def read(key):
        report = store.get(key)
        if report is None:
            abort(404)
        return report

    @app.get('/api/extractions/<key>')
    def status(key):
        return jsonify(summary(key, read(key)))

    @app.delete('/api/extractions/<key>')
    def delete(key):
        store.delete(key)
        return '', 204

    def attachment(data, name, mime):
        return send_file(io.BytesIO(data), as_attachment=True, download_name=name, mimetype=mime, conditional=False, etag=False)

    @app.get('/api/extractions/<key>/<int:number>.csv')
    def one(key, number):
        report = read(key)
        if not 1 <= number <= len(report['tables']):
            abort(404)
        t = report['tables'][number - 1]
        return attachment(exports.csv_bytes(t['rows']), exports.csv_name(report, t), 'text/csv')

    @app.get('/api/extractions/<key>/all.<ext>')
    def all_tables(key, ext):
        choices = {'xlsx': (exports.workbook, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
                   'json': (exports.as_json, 'application/json'), 'zip': (exports.archive, 'application/zip')}
        if ext not in choices:
            abort(404)
        report = read(key)
        render, mime = choices[ext]
        return attachment(render(report), f"extraction_{report['name']}.{ext}", mime)

    @app.cli.command('purge')
    def purge():
        print(store.purge())

    return app
