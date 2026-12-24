"""Offline checks that navigation is shared, stable and preserves report bodies."""
import re
import unittest
from urllib.parse import urljoin
from site_chrome import LINKS, chrome, shell, refresh_chrome

class SiteChromeTests(unittest.TestCase):
    def test_all_seven_links_and_active_tab(self):
        for _,_,key in LINKS:
            head=chrome(key,'../')
            self.assertEqual(head.count('aria-current="page"'),1)
            for label,path,k in LINKS:
                self.assertIn(f'href="../{path}"',head)
                self.assertIn(f'>{label}</a>',head)
            self.assertIn('V Stock Intelligence',head)
    def test_legacy_headers_respect_prefix_and_base(self):
        raw='<html><head><base href="../"></head><body><div id="classic-return">Old</div><div id="body">Original report</div><script>const old=true;</script></body></html>'
        page=refresh_chrome(raw,'classic','./')
        self.assertNotIn('id="classic-return"',page)
        self.assertIn('<base href="../">',page)
        self.assertIn('<div id="body">Original report</div><script>const old=true;</script>',page)
        self.assertIn('href="./us-opportunities/"',page)
        self.assertEqual(refresh_chrome(page,'classic','./'),page)
        self.assertEqual(urljoin('https://example.test/project/', './us-opportunities/'),'https://example.test/project/us-opportunities/')
    def test_legacy_micron_and_guide_body_unchanged(self):
        raw='<html><head><style>body{color:blue}</style></head><body><section>Original research</section></body></html>'
        for active in ('micron','guide'):
            result=refresh_chrome(raw,active,'../')
            self.assertIn('<section>Original research</section>',result)
            self.assertIn('<style>body{color:blue}</style>',result)
            self.assertIn('href="../assets/site-chrome.css"',result)
            self.assertEqual(result,refresh_chrome(result,active,'../'))
    def test_modern_shell_refresh_and_duplicate_protection(self):
        raw=shell('Test','us','<p>Important content</p>','../',extra_css=('assets/opportunities.css',))
        updated=refresh_chrome(raw,'us','../')
        self.assertEqual(updated.count('id="vs-site-chrome"'),1)
        self.assertEqual(updated.count('assets/site-chrome.css'),1)
        self.assertIn('<p>Important content</p>',updated)
        self.assertEqual(updated,refresh_chrome(updated,'us','../'))
    def test_previous_modern_header_is_replaced(self):
        raw='<html><head></head><body><header class="vs-top">Old</header><nav class="vs-nav">Previous menu</nav><main>Content</main></body></html>'
        page=refresh_chrome(raw,'overview','./')
        self.assertNotIn('Previous menu',page)
        self.assertIn('<main>Content</main>',page)
        self.assertIn('href="./us-opportunities/"',page)

if __name__=='__main__':
    unittest.main()
