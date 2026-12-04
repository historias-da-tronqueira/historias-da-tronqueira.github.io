"""Gera as páginas de episódio do site a partir do feed público do canal no YouTube (sem chave nem token).

Cada longo vira /episodios/<slug>.html, com o vídeo, a descrição (resumo, fontes e aviso de IA) e dados
estruturados VideoObject para o Google. Também gera /episodios/index.html, sitemap.xml e robots.txt.
O feed só traz os 15 envios mais recentes; por isso o acervo fica em episodios/acervo.json e só cresce.
"""
import html
import json
from xml.sax.saxutils import escape
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CANAL = 'UCePukwDVZTfDIVCHhbu0Lgg'
FEED = f'https://www.youtube.com/feeds/videos.xml?channel_id={CANAL}'
SITE = 'https://historias-da-tronqueira.github.io'
SPOTIFY = 'https://open.spotify.com/show/7l3grf2ruIfBGefH92MdtN'
RAIZ = Path(__file__).resolve().parents[1]
DIR = RAIZ / 'episodios'
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015',
      'media': 'http://search.yahoo.com/mrss/'}

ESTILO = ('body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;line-height:1.65;'
          'color:#1d1a17;background:#f6f1e7}h1{font-size:1.9rem;line-height:1.25}a{color:#8c1c13}'
          '.video{position:relative;padding-top:56.25%;margin:20px 0}.video iframe{position:absolute;inset:0;'
          'width:100%;height:100%;border:0}footer,nav{font-size:.9rem;color:#5b534a}li{margin:.4em 0}'
          '.desc{white-space:pre-wrap}')


ID_VIDEO = re.compile(r'^[A-Za-z0-9_-]{11}$')
SLUG_OK = re.compile(r'^[a-z0-9-]{1,90}$')
AVISO_IA = 'Narração e imagens geradas com inteligência artificial'


def json_ld(dados: dict) -> str:
    """JSON dentro de <script>: escapa < > & para um título nunca fechar a tag (auditoria S14-09)."""
    return (json.dumps(dados, ensure_ascii=False)
            .replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026'))


def sem_aviso_ia(texto: str) -> str:
    """Diretriz editorial de 29/11: sem aviso voluntário de IA no texto público (o rótulo do YouTube continua)."""
    linhas = [l for l in texto.split('\n') if not l.strip().startswith(AVISO_IA)]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(linhas)).strip('\n')


def slug(t: str) -> str:
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')[:80]


def ler_feed(xml_bytes: bytes) -> list:
    raiz = ET.fromstring(xml_bytes)
    out = []
    for e in raiz.findall('a:entry', NS):
        titulo = e.findtext('a:title', '', NS)
        grupo = e.find('media:group', NS)
        desc = grupo.findtext('media:description', '', NS) if grupo is not None else ''
        thumb = grupo.find('media:thumbnail', NS).get('url') if grupo is not None and grupo.find('media:thumbnail', NS) is not None else ''
        out.append({'video_id': e.findtext('yt:videoId', '', NS), 'titulo': titulo, 'descricao': desc,
                    'publicado_em': e.findtext('a:published', '', NS), 'miniatura': thumb,
                    'short': '#shorts' in titulo.lower()})
    return out


def _linkar(texto: str) -> str:
    esc = html.escape(texto)
    return re.sub(r'(https?://[^\s<]+)', r'<a href="\1" rel="nofollow noopener">\1</a>', esc)


def pagina(ep: dict) -> str:
    resumo = sem_aviso_ia(ep['descricao']).split('\n\n')[0][:300]
    ld = {'@context': 'https://schema.org', '@type': 'VideoObject', 'name': ep['titulo'], 'description': resumo,
          'thumbnailUrl': [ep['miniatura'] or f"https://i.ytimg.com/vi/{ep['video_id']}/hqdefault.jpg"],
          'uploadDate': ep['publicado_em'], 'embedUrl': f"https://www.youtube-nocookie.com/embed/{ep['video_id']}",
          'contentUrl': f"https://www.youtube.com/watch?v={ep['video_id']}", 'inLanguage': 'pt-BR',
          'publisher': {'@type': 'Organization', 'name': 'Histórias da Tronqueira', 'url': SITE}}
    url = f"{SITE}/episodios/{ep['slug']}.html"
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(ep['titulo'])} | Histórias da Tronqueira</title>
<meta name="description" content="{html.escape(resumo)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(ep['titulo'])}"><meta property="og:type" content="video.other">
<meta property="og:image" content="{html.escape(ld['thumbnailUrl'][0])}"><meta property="og:url" content="{url}">
<script type="application/ld+json">{json_ld(ld)}</script>
<style>{ESTILO}</style></head><body>
<nav><a href="../index.html">Histórias da Tronqueira</a> · <a href="index.html">Todos os episódios</a></nav>
<h1>{html.escape(ep['titulo'])}</h1>
<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{ep['video_id']}" title="{html.escape(ep['titulo'])}" loading="lazy" allowfullscreen></iframe></div>
<div class="desc">{_linkar(sem_aviso_ia(ep['descricao']))}</div>
<p><a href="https://www.youtube.com/watch?v={ep['video_id']}">Assistir no YouTube</a> · <a href="{SPOTIFY}">Ouvir no Spotify</a></p>
<footer>Histórias contadas a partir de pesquisa com fontes. Fundamento é de cada casa: aqui não se ensina ritual.</footer>
</body></html>
"""


def indice(eps: list) -> str:
    itens = '\n'.join(f'<li><a href="{e["slug"]}.html">{html.escape(e["titulo"])}</a> <small>({e["publicado_em"][:10]})</small></li>'
                      for e in eps)
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Episódios | Histórias da Tronqueira</title>
<meta name="description" content="Histórias de orixás, exus, pombagiras e malandros, contadas com fonte. Todos os episódios do canal.">
<link rel="canonical" href="{SITE}/episodios/">
<style>{ESTILO}</style></head><body>
<nav><a href="../index.html">Histórias da Tronqueira</a></nav>
<h1>Episódios</h1>
<p>Histórias de orixás, exus, pombagiras e malandros, contadas como se conta à noite na porta do terreiro, e com fonte. Episódio novo toda terça, quinta e sábado, às 19h.</p>
<ul>
{itens}
</ul>
</body></html>
"""


def main(xml_bytes: bytes | None = None):
    if xml_bytes is None:
        req = urllib.request.Request(FEED, headers={'User-Agent': 'Mozilla/5.0 (site historias-da-tronqueira)'})
        xml_bytes = urllib.request.urlopen(req, timeout=60).read()
    DIR.mkdir(exist_ok=True)
    arq = DIR / 'acervo.json'
    acervo = {e['video_id']: e for e in json.loads(arq.read_text(encoding='utf-8'))} if arq.exists() else {}
    for e in ler_feed(xml_bytes):
        if e['short'] or not ID_VIDEO.match(e['video_id'] or ''):      # ID estranho não vira caminho (S14-10)
            continue
        e['slug'] = acervo.get(e['video_id'], {}).get('slug') or slug(e['titulo'])
        acervo[e['video_id']] = e
    eps = sorted((e for e in acervo.values() if ID_VIDEO.match(e.get('video_id') or '')
                  and SLUG_OK.match(e.get('slug') or '')), key=lambda e: e['publicado_em'], reverse=True)
    for e in eps:
        (DIR / f"{e['slug']}.html").write_text(pagina(e), encoding='utf-8')
    (DIR / 'index.html').write_text(indice(eps), encoding='utf-8')
    arq.write_text(json.dumps(eps, ensure_ascii=False, indent=1), encoding='utf-8')
    urls = [f'{SITE}/', f'{SITE}/episodios/'] + [f"{SITE}/episodios/{e['slug']}.html" for e in eps]
    (RAIZ / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + '\n'.join(f'<url><loc>{escape(u)}</loc></url>' for u in urls) + '\n</urlset>\n', encoding='utf-8')
    (RAIZ / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n', encoding='utf-8')
    print(f'{len(eps)} episódios no site')


if __name__ == '__main__':
    main(Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else None)
