"""Test de bout en bout contre le conteneur local uniquement (Chrome et Playwright)."""
import os
from zipfile import ZipFile
from playwright.sync_api import expect, sync_playwright
from tests.sample import sample


def check_copy(page):
    cards = page.locator('#tables article')
    for index, city in enumerate(('Paris', 'Lyon'), 1):
        card = cards.nth(index - 1)
        button = card.get_by_role('button', name=f'Copier le tableau {index}')
        # La copie doit fonctionner même si l’aperçu ne contient qu’une ligne.
        card.locator('tr:not(:first-child)').evaluate_all('rows => rows.forEach(row => row.remove())')
        button.click()
        expect(card.get_by_role('status')).to_contain_text(f'Tableau {index} copié')
        assert page.evaluate('navigator.clipboard.readText()') == f"Ville\tCode\n{city}\t0012\nTest\t'=1+1"
        expect(button).to_be_enabled()
    source = '\ufeff"Été; hiver";"a""b"\r\n"avec\nretour";""\r\n'
    assert page.evaluate('s => toTSV(s, {height:2,width:2})', source) == 'Été; hiver\t"a""b"\n"avec\nretour"\t'
    with page.expect_download() as transfer:
        cards.first.locator('a').click()
    assert transfer.value.suggested_filename == 'extraction_exemple_001.csv'
    page.route('**/1.csv', lambda route: route.fulfill(status=404, body=''))
    cards.first.locator('button').click()
    expect(cards.first.get_by_role('status')).to_contain_text('expiré')
    expect(cards.first.locator('button')).to_be_enabled()
    page.unroute('**/1.csv')


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context(http_credentials={'username': 'admin', 'password': os.environ['APP_PASSWORD']})
        context.grant_permissions(['clipboard-read', 'clipboard-write'], origin='http://127.0.0.1:8000')
        page = context.new_page()
        page_errors = []
        page.on('pageerror', lambda exc: page_errors.append(str(exc)))
        page.goto('http://127.0.0.1:8000/')
        uploader = page.locator('#file')
        uploader.set_input_files({'name': 'exemple.pdf', 'mimeType': 'application/pdf', 'buffer': sample()})
        page.locator('#submit').click()
        expect(page.locator('#tables article')).to_have_count(2, timeout=45000)
        expect(page.locator('#tables')).to_contain_text('Paris')
        expect(page.locator('#tables')).to_contain_text('Lyon')
        expect(page.locator('#tables')).to_contain_text('0012')
        expect(page.locator('#issues')).to_contain_text('Page 2')
        check_copy(page)
        with page.expect_download() as transfer:
            page.locator('#downloads a[href$=".xlsx"]').click()
        download = transfer.value
        assert download.suggested_filename == 'extraction_exemple.xlsx'
        with ZipFile(download.path()) as book:
            assert 'xl/worksheets/sheet2.xml' in book.namelist()
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('#delete').click()
        expect(page.locator('#status')).to_contain_text('Résultats supprimés')
        expect(page.locator('#results')).to_be_hidden()
        uploader.set_input_files({'name': 'faux.pdf', 'mimeType': 'application/pdf', 'buffer': b'invalide'})
        page.locator('#submit').click()
        expect(page.locator('#status')).to_contain_text('PDF invalide')
        expect(page.locator('#results')).to_be_hidden()
        assert not page_errors, page_errors
        context.close()
        browser.close()
        print('Parcours Chrome et presse-papiers validés')


if __name__ == '__main__':
    main()
