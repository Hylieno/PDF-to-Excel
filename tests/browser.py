"""Test de bout en bout contre le conteneur local uniquement (Chrome et Playwright)."""
import os
from zipfile import ZipFile
from playwright.sync_api import expect, sync_playwright
from tests.sample import sample


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context(http_credentials={'username': 'admin', 'password': os.environ['APP_PASSWORD']})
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
        print('Parcours Chrome validé')


if __name__ == '__main__':
    main()
