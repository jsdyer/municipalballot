"""Check the built explorer at a project subpath and phone width."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def main():
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / 'dist', Path(temporary) / 'example-tool')
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(f'http://127.0.0.1:{server.server_port}/example-tool/')
                page.wait_for_selector('.record', timeout=30000)
                assert 'matching record' in page.locator('#status').inner_text()
                assert page.locator('#query').bounding_box()['y'] < 844
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.locator('#query').fill('<img src=x onerror=alert(1)>')
                page.wait_for_timeout(350)
                assert page.locator('img').count() == 0
                assert '0 matching records' in page.locator('#status').inner_text()
                base = f'http://127.0.0.1:{server.server_port}/example-tool/'
                for width in [320, 1200]:
                    page.set_viewport_size(dict(width=width, height=950))
                    page.goto(base)
                    page.wait_for_selector('.tally')
                    assert page.locator('.record').count() == 6
                    assert '1,342 votes' in page.locator('.record').nth(0).inner_text()
                    assert '2,843 votes' in page.locator('.record').nth(1).inner_text()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.select_option('#year', '2022')
                    page.fill('#query','Mayor')
                    assert page.locator('.record').count() == 2
                    assert page.locator('.won').count() == 2
                    page.goto(base+'?area=ON%3AToronto&q=1972+Mayor')
                    page.wait_for_selector('.record')
                    page.fill('#group','Langley')
                    page.locator('#suggest').get_by_text('Langley Township',exact=True).click()
                    page.wait_for_selector('.tally')
                    assert page.input_value('#query') == ''
                    page.select_option('#year','2025')
                    assert 'Blair Whitmarsh' in page.locator('.record').inner_text()
                    page.goto(base+page.get_attribute('#share','href'))
                    page.wait_for_selector('.tally')
                    assert page.input_value('#year') == '2025'
                    assert page.locator('.record').count() == 1
                    page.goto(base+'places/langley-city-2026/')
                    assert 'Delaney Mack' in page.inner_text('main')
                    page.get_by_text('Explore these results and change year').click()
                    page.wait_for_selector('.tally')
                    assert page.locator('.record').count() == 3
                    assert page.locator('#year').input_value() == '2026'
                    assert 'Jay Lundgren' not in page.inner_text('#results')
                    page.goto(base+'places/langley-township-2026/')
                    assert page.locator('.record').count() == 3
                    assert 'By-election' not in page.inner_text('main')
                    page.goto(base+'?area=BC%3ALangley&q=2026')
                    page.wait_for_selector('.tally')
                    assert page.locator('.record').count() == 6
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
    print('Browser checks passed: default result, safe search and mobile layout')

if __name__ == '__main__':
    main()
