"""Regressões de SEO do gerador, sem rede nem dependências externas."""
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import gerar_episodios as g


class Cabeca(HTMLParser):
    def __init__(self, documento):
        super().__init__()
        self.title = ''
        self.h1 = ''
        self.meta = {}
        self.canonical = ''
        self.ld = []
        self.iframes = []
        self.links = []
        self._capture = None
        self.feed(documento)

    def handle_starttag(self, tag, attrs):
        at = dict(attrs)
        if tag in ('title', 'h1'):
            self._capture = tag
        elif tag == 'script' and at.get('type') == 'application/ld+json':
            self._capture = 'json'
        elif tag == 'iframe':
            self.iframes.append(at.get('src'))
        elif tag == 'a':
            self.links.append(at.get('href'))
        elif tag == 'meta':
            self.meta[at.get('name', at.get('property'))] = at.get('content')
        elif tag == 'link' and at.get('rel') == 'canonical':
            self.canonical = at['href']

    def handle_data(self, data):
        if self._capture == 'title':
            self.title += data
        elif self._capture == 'h1':
            self.h1 += data
        elif self._capture == 'json':
            self.ld.append(json.loads(data))

    def handle_endtag(self, tag):
        if tag in ('title', 'h1', 'script'):
            self._capture = None


class SeoTest(unittest.TestCase):
    def test_sufixo_na_fronteira_e_titulo_intacto(self):
        marca = ' | Histórias da Tronqueira'
        t = 'a' * (70 - len(marca))
        self.assertEqual(g._titulo_seo_episodio(t), t + marca)
        self.assertEqual(g._titulo_seo_episodio(t + 'b'), t + 'b')
        longo = 'Um título editorial intencionalmente extenso ' * 2
        self.assertEqual(g._titulo_seo_episodio(longo), longo)

    def test_escapamento_e_tag_og(self):
        doc = g._cabeca('Orixá & <história>', 'desc', g.SITE + '/', '',
                        titulo_seo='Orixá & <mito>')
        self.assertIn('<title>Orixá &amp; &lt;mito&gt;</title>', doc)
        d = Cabeca(doc)
        self.assertEqual(d.title, 'Orixá & <mito>')
        self.assertEqual(d.meta['og:title'], 'Orixá & <história>')

    def test_geracao_offline_com_acervo_real(self):
        # Usa o mesmo entry point do workflow, com um feed vazio local e o
        # acervo persistido (incluindo textos), sem sobrepor o checkout.
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / 'ferramentas').mkdir()
            shutil.copy2(g.__file__, raiz / 'ferramentas/gerar_episodios.py')
            shutil.copytree(g.DIR, raiz / 'episodios')
            feed = raiz / 'feed.xml'
            feed.write_bytes(b'<feed xmlns="http://www.w3.org/2005/Atom"/>')
            subprocess.run([sys.executable, str(raiz / 'ferramentas/gerar_episodios.py'), str(feed)],
                           check=True, capture_output=True)
            acervo = json.loads((g.DIR / 'acervo.json').read_text())
            self.assertTrue(acervo)
            self.assertEqual(json.loads((raiz / 'episodios/acervo.json').read_text()), acervo)
            for ep in acervo:
                with self.subTest(slug=ep['slug']):
                    doc = Cabeca((raiz / 'episodios' / (ep['slug'] + '.html')).read_text())
                    self.assertEqual(doc.title, g._titulo_seo_episodio(ep['titulo']))
                    self.assertIn(ep['titulo'], doc.title)
                    self.assertEqual(doc.h1, ep['titulo'])
                    self.assertEqual(doc.meta['og:title'], ep['titulo'] + ' | Histórias da Tronqueira')
                    self.assertEqual(doc.ld[0]['name'], ep['titulo'])
                    self.assertEqual(doc.ld[0]['@type'], 'VideoObject')
                    self.assertNotIn('contentUrl', doc.ld[0])
                    self.assertEqual(doc.ld[0]['embedUrl'], f"https://www.youtube-nocookie.com/embed/{ep['video_id']}")
                    self.assertIn(doc.ld[0]['embedUrl'], doc.iframes)
                    self.assertIn(f"https://www.youtube.com/watch?v={ep['video_id']}", doc.links)
                    self.assertEqual(doc.canonical, f"{g.SITE}/episodios/{ep['slug']}.html")
                    if len(ep['titulo']) <= 70:
                        self.assertLessEqual(len(doc.title), 70)
            home = Cabeca((raiz / 'index.html').read_text())
            self.assertLessEqual(len(home.title), 70)
            self.assertEqual(home.h1, 'Histórias da Tronqueira')
            self.assertEqual(home.meta['og:title'], 'Histórias da Tronqueira · mitos de orixás, exus e pombagiras, contados com fonte')
            indice = Cabeca((raiz / 'episodios/index.html').read_text())
            self.assertTrue(110 <= len(indice.meta['description']) <= 158)
            self.assertEqual(indice.meta['og:description'], indice.meta['description'])
            for f in ('sitemap.xml', 'robots.txt', 'privacidade.html', 'termos.html', '404.html'):
                self.assertEqual((raiz / f).read_bytes(), (g.RAIZ / f).read_bytes())


if __name__ == '__main__':
    unittest.main()
