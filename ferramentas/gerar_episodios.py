"""Gera as páginas de episódio do site a partir do feed público do canal no YouTube (sem chave nem token).

Cada longo vira /episodios/<slug>.html, com o vídeo, a descrição (resumo, fontes e aviso de IA) e dados
estruturados VideoObject para o Google. Também gera a página inicial, /episodios/index.html, privacidade, termos,
sitemap.xml e robots.txt, todos com a identidade do canal (assets/site.css).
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

YOUTUBE = f'https://www.youtube.com/channel/{CANAL}'
INSCREVER = f'{YOUTUBE}?sub_confirmation=1'
KINDLE = 'https://www.amazon.com.br/dp/B0HS1BNWHD'
IMPRESSO = 'https://clubedeautores.com.br/livro/historias-da-tronqueira'
CONTATO = 'historiasdatronqueira@gmail.com'
PERFIS = [YOUTUBE, 'https://www.instagram.com/historiasdatronqueira/', 'https://www.facebook.com/profile.php?id=61597084672379',
          SPOTIFY, 'https://br.pinterest.com/histriasdatronqueira/']
FRASE_GUIA = 'Antes de entrar no terreiro, a história passa por aqui.'
DESCRICAO_CANAL = ('Canal no YouTube de histórias narradas sobre mitos, orixás e entidades das religiões de matriz africana '
                   'no Brasil, contadas com respeito às tradições e com as fontes citadas em cada episódio.')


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


def _resumo(ep: dict) -> str:
    return sem_aviso_ia(ep['descricao']).split('\n\n')[0][:300]


def _meta(texto: str, limite: int = 158) -> str:
    """Descrição para o Google: até ~158 caracteres, cortada em palavra inteira (o Google corta o resto)."""
    texto = ' '.join(texto.split())
    if len(texto) <= limite:
        return texto
    return texto[:limite].rsplit(' ', 1)[0].rstrip(',;:—-') + '…'


def _miniatura(ep: dict, tamanho: str = 'hqdefault') -> str:
    return f"https://i.ytimg.com/vi/{ep['video_id']}/{tamanho}.jpg"


def _titulo_seo_episodio(titulo: str) -> str:
    """Preserva o título editorial e omite apenas o sufixo de marca quando excede
    a referência de 70 caracteres. O site continua identificado por og:site_name.
    Títulos editoriais maiores não são truncados automaticamente."""
    com_marca = f'{titulo} | Histórias da Tronqueira'
    return com_marca if len(com_marca) <= 70 else titulo


def _cabeca(titulo: str, descricao: str, canonical: str, r: str, extra: str = '', imagem: str = '',
           tipo: str = 'website', titulo_seo: str | None = None) -> str:
    """<head> comum. `r` é o caminho até a raiz do site ('' na raiz, '../' em /episodios/)."""
    imagem = imagem or f'{SITE}/assets/img/og.jpg'
    descricao = _meta(descricao)
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titulo_seo if titulo_seo is not None else titulo)}</title>
<meta name="description" content="{html.escape(descricao)}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#0E1116">
<meta property="og:site_name" content="Histórias da Tronqueira"><meta property="og:locale" content="pt_BR"><meta property="og:type" content="{tipo}">
<meta property="og:title" content="{html.escape(titulo)}"><meta property="og:description" content="{html.escape(descricao)}">
<meta property="og:image" content="{html.escape(imagem)}"><meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{r}favicon.png" type="image/png"><link rel="apple-touch-icon" href="{r}assets/img/apple-touch-icon.png">
<link rel="preload" href="{r}assets/fontes/cormorant.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{r}assets/site.css">
{extra}</head><body>"""


def _topo(r: str) -> str:
    return f"""<header class="topo"><div class="envelope">
<a class="marca" href="{r}index.html"><img src="{r}assets/img/simbolo-96.png" alt="" width="30" height="34"><span>Histórias da Tronqueira</span></a>
<nav class="menu" aria-label="Principal"><a href="{r}episodios/">Episódios</a><a href="{r}index.html#livro">Livro</a><a href="{SPOTIFY}">Podcast</a>
<a class="botao botao-vela botao-pequeno" href="{INSCREVER}">Inscrever-se</a></nav>
</div></header>"""


def _rodape(r: str) -> str:
    return f"""<footer class="rodape"><div class="envelope">
<div><a class="marca" href="{r}index.html"><img src="{r}assets/img/simbolo-96.png" alt="" width="30" height="34"><span>Histórias da Tronqueira</span></a>
<p class="frase">{FRASE_GUIA}</p>
<small>Fundamento é de cada casa: aqui não se ensina ritual.</small>
<small>Contato: <a href="mailto:{CONTATO}">{CONTATO}</a></small></div>
<nav aria-label="Rodapé"><a href="{r}episodios/">Todos os episódios</a><a href="{YOUTUBE}">Canal no YouTube</a>
<a href="{SPOTIFY}">Podcast no Spotify</a><a href="{KINDLE}">Ebook (Kindle)</a><a href="{IMPRESSO}">Livro impresso</a>
<a href="{r}index.html#ferramenta">Tronqueira Publicador</a><a href="{r}privacidade.html">Política de privacidade</a><a href="{r}termos.html">Termos de uso</a></nav>
</div></footer>
</body></html>
"""


def _cartao(ep: dict, prefixo: str) -> str:
    """Cartão de episódio; `prefixo` leva de onde a grade está até /episodios/."""
    t = html.escape(ep['titulo'])
    return f"""<a class="cartao" href="{prefixo}{ep['slug']}.html">
<span class="capa-video"><img src="{_miniatura(ep)}" alt="" loading="lazy" width="480" height="270"></span>
<span><h3>{t}</h3><span class="data">{_data(ep)}</span></span></a>"""


MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
         'novembro', 'dezembro']


def _data(ep: dict) -> str:
    try:
        a, m, d = ep['publicado_em'][:10].split('-')
        return f'{int(d)} de {MESES[int(m) - 1]} de {a}'
    except (ValueError, IndexError, KeyError):
        return ''


def _livro(r: str, compacto: bool = False) -> str:
    texto = ('18 histórias de orixás, voduns, mestres da Jurema, Exus, Pombagiras e lwa do Vodu haitiano, com as cores, '
             'os dias, as saudações, as comidas e os símbolos de cada um.') if compacto else (
        'Mitos, encantados e memórias das religiões afro-brasileiras e da diáspora. São 18 histórias de orixás, voduns, '
        'mestres da Jurema, Exus, Pombagiras e lwa do Vodu haitiano, com as cores, os dias, as saudações, as comidas e '
        'os símbolos de cada um. Tem ilustrações, glossário e referências.')
    return f"""<div class="livro">
<img src="{r}assets/img/livro-capa.webp" alt="Capa do livro Histórias da Tronqueira, volume 1" width="260" height="390" loading="lazy">
<div><p class="olho">O livro do canal</p><h2>Histórias da Tronqueira, vol. 1</h2>
<p>{texto}</p>
<div class="acoes"><a class="botao botao-vela" href="{KINDLE}">Ebook na Amazon (Kindle)</a>
<a class="botao botao-linha" href="{IMPRESSO}">Livro impresso no Clube de Autores</a></div></div>
</div>"""


def _texto(ep: dict) -> list:
    """Narração do episódio, exportada do repositório dos dados (scripts/texto_para_site.py) para
    episodios/textos/<video_id>.json. Sem o arquivo, a página sai sem a seção 'A história'."""
    arq = DIR / 'textos' / f"{ep['video_id']}.json"
    if not arq.exists():
        return []
    try:
        dados = json.loads(arq.read_text(encoding='utf-8'))
    except ValueError:
        return []
    return [p for p in dados.get('paragrafos', []) if isinstance(p, str) and p.strip()]


def pagina(ep: dict, outros: list | None = None) -> str:
    resumo = _resumo(ep)
    texto = _texto(ep)
    ld = {'@context': 'https://schema.org', '@type': 'VideoObject', 'name': ep['titulo'], 'description': resumo,
          'thumbnailUrl': [ep['miniatura'] or _miniatura(ep)],
          'uploadDate': ep['publicado_em'], 'embedUrl': f"https://www.youtube-nocookie.com/embed/{ep['video_id']}",
          'contentUrl': f"https://www.youtube.com/watch?v={ep['video_id']}", 'inLanguage': 'pt-BR',
          'publisher': {'@type': 'Organization', 'name': 'Histórias da Tronqueira', 'url': SITE}}
    if texto:
        ld['transcript'] = '\n\n'.join(texto)
    url = f"{SITE}/episodios/{ep['slug']}.html"
    historia = ''
    if texto:
        historia = ('<section class="historia" aria-labelledby="a-historia"><h2 id="a-historia">A história</h2>\n'
                    + '\n'.join(f'<p>{html.escape(t)}</p>' for t in texto) + '\n</section>')
    trilha = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Início', 'item': f'{SITE}/'},
        {'@type': 'ListItem', 'position': 2, 'name': 'Episódios', 'item': f'{SITE}/episodios/'},
        {'@type': 'ListItem', 'position': 3, 'name': ep['titulo'], 'item': url}]}
    mais = ''
    if outros:
        mais = ('<section class="secao"><div class="envelope"><div class="cabeca-secao"><h2>Mais histórias</h2>'
                '<a href="index.html">Ver todas</a></div><div class="grade">'
                + '\n'.join(_cartao(o, '') for o in outros[:3]) + '</div></div></section>')
    return (_cabeca(f"{ep['titulo']} | Histórias da Tronqueira", resumo, url, '../',
                    f'<script type="application/ld+json">{json_ld(ld)}</script>\n'
                    f'<script type="application/ld+json">{json_ld(trilha)}</script>\n', ld['thumbnailUrl'][0], 'video.other', titulo_seo=_titulo_seo_episodio(ep['titulo']))
            + _topo('../') + f"""
<main><article class="episodio"><div class="leitura">
<p class="trilha"><a href="../index.html">Início</a> › <a href="index.html">Episódios</a></p>
<h1>{html.escape(ep['titulo'])}</h1>
<p class="data">{_data(ep)}</p>
<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{ep['video_id']}" title="{html.escape(ep['titulo'])}" loading="lazy" allowfullscreen></iframe></div>
<div class="acoes"><a class="botao botao-vela" href="{INSCREVER}">Inscrever-se no canal</a>
<a class="botao botao-linha" href="https://www.youtube.com/watch?v={ep['video_id']}">Assistir no YouTube</a>
<a class="botao botao-linha" href="{SPOTIFY}">Ouvir no Spotify</a></div>
{historia}
<h2 class="sobre">Sobre este episódio</h2>
<div class="desc">{_linkar(sem_aviso_ia(ep['descricao']))}</div>
</div></article>
{mais}
<section class="secao"><div class="envelope">{_livro('../', compacto=True)}</div></section>
</main>""" + _rodape('../'))


def indice(eps: list) -> str:
    lista = {'@context': 'https://schema.org', '@type': 'ItemList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'url': f"{SITE}/episodios/{e['slug']}.html", 'name': e['titulo']}
        for i, e in enumerate(eps)]}
    return (_cabeca('Episódios | Histórias da Tronqueira',
                    'Explore o acervo de histórias de orixás, exus, pombagiras e malandros, com vídeos, narrativas e fontes sobre as religiões de matriz africana.',
                    f'{SITE}/episodios/', '../', f'<script type="application/ld+json">{json_ld(lista)}</script>\n')
            + _topo('../') + f"""
<main><section class="secao"><div class="envelope">
<p class="olho">Acervo</p><h1>Episódios</h1>
<p style="color:var(--papel-2);max-width:62ch">Histórias de orixás, exus, pombagiras e malandros, contadas como se conta à noite na porta do terreiro, e com fonte.</p>
<div class="grade" style="margin-top:30px">
{chr(10).join(_cartao(e, '') for e in eps)}
</div></div></section></main>""" + _rodape('../'))


FERRAMENTA = """<section class="secao" id="ferramenta"><div class="leitura ferramenta">
<h2>Tronqueira Publicador</h2>
<p>O Tronqueira Publicador é a ferramenta interna do canal. Ela é usada só pelo dono do canal, na própria conta, para:</p>
<ul>
<li>enviar ao canal os episódios já produzidos e revisados, com título, descrição, miniatura e legenda;</li>
<li>marcar cada envio como conteúdo alterado ou sintético (narração e imagens geradas com inteligência artificial) e como não destinado a crianças;</li>
<li>ler as métricas do próprio canal para um relatório semanal.</li>
</ul>
<p>A ferramenta não é oferecida ao público, não acessa contas de terceiros e não coleta dados de espectadores.</p>
<p><strong>Esta ferramenta usa os Serviços de API do YouTube.</strong> Ao usá-la, o usuário concorda com os <a href="https://www.youtube.com/t/terms">Termos de Serviço do YouTube</a>. Os dados são tratados conforme a <a href="https://policies.google.com/privacy">Política de Privacidade do Google</a>.</p>
<p><a href="privacidade.html">Política de privacidade</a> · <a href="termos.html">Termos de uso</a></p>
</div></section>"""


def inicio(eps: list) -> str:
    """Página inicial: abertura com o banner, o episódio mais recente, a grade, o livro, o podcast e a ferramenta
    (o texto da ferramenta e os links de privacidade e termos ficam na página inicial: exigência da verificação do
    Google para o acesso à API do YouTube)."""
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'Organization', '@id': f'{SITE}/#canal', 'name': 'Histórias da Tronqueira', 'url': f'{SITE}/',
         'logo': f'{SITE}/marca/avatar_800.jpg', 'description': DESCRICAO_CANAL, 'sameAs': PERFIS,
         'email': CONTATO},
        {'@type': 'WebSite', '@id': f'{SITE}/#site', 'name': 'Histórias da Tronqueira', 'url': f'{SITE}/',
         'inLanguage': 'pt-BR', 'publisher': {'@id': f'{SITE}/#canal'}},
        {'@type': 'Book', 'name': 'Histórias da Tronqueira, vol. 1', 'inLanguage': 'pt-BR',
         'image': f'{SITE}/assets/img/livro-capa.webp', 'publisher': {'@id': f'{SITE}/#canal'},
         'description': 'Mitos, encantados e memórias das religiões afro-brasileiras e da diáspora: 18 histórias.',
         'url': f'{SITE}/#livro', 'sameAs': [KINDLE, IMPRESSO]}]}
    destaque = grade = ''
    if eps:
        d = eps[0]
        destaque = f"""<section class="secao"><div class="envelope destaque">
<a class="capa-video" href="episodios/{d['slug']}.html"><img src="{_miniatura(d, 'sddefault')}" alt="" width="640" height="360">
<span class="play" aria-hidden="true"><span></span></span><span class="so-leitor">Assistir</span></a>
<div><p class="olho">Episódio mais recente</p><h2>{html.escape(d['titulo'])}</h2><p class="data">{_data(d)}</p>
<p class="resumo">{html.escape(_resumo(d))}</p>
<div class="acoes"><a class="botao botao-vela" href="episodios/{d['slug']}.html">Assistir agora</a>
<a class="botao botao-linha" href="{INSCREVER}">Inscrever-se no canal</a></div></div>
</div></section>"""
        if len(eps) > 1:
            grade = ('<section class="secao"><div class="envelope"><div class="cabeca-secao"><div><p class="olho">Acervo</p>'
                     '<h2>Outras histórias</h2></div><a class="botao botao-linha botao-pequeno" href="episodios/">Ver todos os episódios</a></div>'
                     '<div class="grade">' + '\n'.join(_cartao(e, 'episodios/') for e in eps[1:7]) + '</div></div></section>')
    return (_cabeca('Histórias da Tronqueira · mitos de orixás, exus e pombagiras, contados com fonte', DESCRICAO_CANAL,
                    f'{SITE}/', '', f'<script type="application/ld+json">{json_ld(ld)}</script>\n'
                    '<link rel="preload" as="image" href="assets/img/banner-960.webp" media="(max-width:960px)">\n',
                    titulo_seo='Histórias da Tronqueira | Orixás, exus e pombagiras')
            + _topo('') + f"""
<main>
<section class="abertura">
<h1 class="so-leitor">Histórias da Tronqueira</h1>
<picture><source media="(max-width:960px)" srcset="assets/img/banner-960.webp"><img src="assets/img/banner-1920.webp" fetchpriority="high"
 alt="Histórias da Tronqueira: mitos de orixás, exus e pombagiras, contados com fonte. Pintura de um homem de terno branco e chapéu numa rua de pedra à noite."
 width="1920" height="1080"></picture>
<div class="chamada"><p class="frase-guia">{FRASE_GUIA}</p>
<p class="sub">{DESCRICAO_CANAL}</p>
<div class="acoes"><a class="botao botao-vela" href="{INSCREVER}">Inscrever-se no YouTube</a>
<a class="botao botao-linha" href="episodios/">Ver os episódios</a></div></div>
</section>
{destaque}
{grade}
<section class="secao" id="livro"><div class="envelope">{_livro('')}</div></section>
<section class="secao"><div class="envelope"><div class="faixa">
<p><strong>Prefere ouvir?</strong>Toda história também sai em áudio, no podcast do canal.</p>
<a class="botao botao-linha" href="{SPOTIFY}">Ouvir no Spotify</a></div></div></section>
<section class="secao"><div class="envelope"><p class="olho">Como contamos</p><h2>Uma vela acesa, uma história de cada vez</h2>
<div class="tres" style="margin-top:24px">
<div><h3>Com fonte</h3><p>Cada história parte de pesquisa. As fontes ficam na descrição de cada episódio.</p></div>
<div><h3>Com respeito</h3><p>Fundamento é de cada casa. Aqui se conta a história; não se ensina ritual.</p></div>
<div><h3>Contada à noite</h3><p>Narração, imagem e silêncio, como se conta na porta do terreiro.</p></div>
</div></div></section>
{FERRAMENTA}
</main>""" + _rodape(''))


PRIVACIDADE = """<h1>Política de privacidade</h1>
<p>Vigente desde 15 de novembro de 2026. Aplica-se ao Tronqueira Publicador, ferramenta interna do canal Histórias da Tronqueira.</p>
<h2>Uso dos Serviços de API do YouTube</h2>
<p>O Tronqueira Publicador usa os Serviços de API do YouTube. Ao usá-lo, o usuário concorda com os <a href="https://www.youtube.com/t/terms">Termos de Serviço do YouTube</a>. O tratamento de dados também segue a <a href="https://policies.google.com/privacy">Política de Privacidade do Google</a>.</p>
<h2>Quem usa</h2>
<p>Só o dono do canal, na própria conta Google. Não há outros usuários.</p>
<h2>Dados acessados</h2>
<ul>
<li>YouTube Data API: enviar vídeos, miniaturas e legendas ao próprio canal e listar e atualizar os vídeos dele.</li>
<li>YouTube Analytics API: ler métricas agregadas do próprio canal (visualizações, tempo de exibição, inscritos).</li>
</ul>
<h2>Como os dados são usados, guardados e compartilhados</h2>
<p>As métricas servem ao relatório interno e a análises estatísticas do próprio canal, como comparar miniaturas e aberturas. O token de acesso fica guardado como segredo criptografado no repositório privado da ferramenta; as métricas agregadas ficam no mesmo repositório privado. Nenhum dado é vendido, compartilhado com terceiros, usado para publicidade ou para treinar modelos de inteligência artificial. Não são usados cookies nem rastreamento.</p>
<p>O uso de dados recebidos das APIs do Google segue a Política de Dados do Usuário dos Serviços de API do Google, incluindo os requisitos de uso limitado.</p>
<h2>Revogação e exclusão</h2>
<p>O acesso pode ser revogado a qualquer momento na <a href="https://security.google.com/settings/security/permissions">página de permissões de segurança do Google</a>. Depois da revogação, o token e os dados obtidos pela API são apagados em até 30 dias. A exclusão também pode ser pedida pelo e-mail historiasdatronqueira@gmail.com.</p>
<h2>Uso das APIs da Meta (Facebook e Instagram)</h2>
<p>A ferramenta também publica vídeos na Página do Facebook e no Instagram do próprio canal e lê os números dessas publicações, como visualizações, curtidas e comentários. Só o dono do canal a usa. Os dados ficam em armazenamento privado, com cópia de segurança, e são tratados apenas por serviços que o canal usa para guardar e analisar os próprios números. O canal não os vende nem os usa para publicidade ou para treinar modelos de inteligência artificial. O acesso pode ser revogado nas configurações do Facebook. Se ele for revogado ou a exclusão for pedida pelo e-mail do canal, os dados são apagados em até 30 dias, inclusive das cópias de segurança.</p>"""

TERMOS = """<h1>Termos de uso</h1>
<p>O Tronqueira Publicador é uma ferramenta interna, de uso exclusivo do dono do canal Histórias da Tronqueira, e não é oferecida a terceiros.</p>
<p>A ferramenta usa os Serviços de API do YouTube. Ao usá-la, o usuário concorda com os <a href="https://www.youtube.com/t/terms">Termos de Serviço do YouTube</a> e com a <a href="https://policies.google.com/privacy">Política de Privacidade do Google</a>.</p>"""


def nao_encontrada() -> str:
    """404 do GitHub Pages: caminhos absolutos, porque a página aparece em qualquer endereço."""
    corpo = (_cabeca('Página não encontrada · Histórias da Tronqueira', 'Esta página não existe.', f'{SITE}/', '/')
             .replace('<meta name="description"', '<meta name="robots" content="noindex"><meta name="description"')
             + _topo('/') + '''
<main><article class="texto"><div class="leitura" style="text-align:center;padding:60px 22px">
<p class="olho">Erro 404</p><h1>Esta trilha não leva a lugar nenhum</h1>
<p style="color:var(--papel-2)">A página que você procurou não existe ou mudou de endereço.</p>
<div class="acoes" style="justify-content:center"><a class="botao botao-vela" href="/episodios/">Ver os episódios</a>
<a class="botao botao-linha" href="/index.html">Voltar ao início</a></div></div></article></main>''' + _rodape('/'))
    return corpo


def texto_legal(titulo: str, corpo: str, arquivo: str) -> str:
    return (_cabeca(f'{titulo} · Histórias da Tronqueira', f'{titulo} do Tronqueira Publicador, ferramenta interna do canal.',
                    f'{SITE}/{arquivo}', '')
            + _topo('') + f'\n<main><article class="texto"><div class="leitura">\n{corpo}\n</div></article></main>' + _rodape(''))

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
    for i, e in enumerate(eps):
        outros = [o for o in eps if o is not e][:3] if i else eps[1:4]
        (DIR / f"{e['slug']}.html").write_text(pagina(e, outros), encoding='utf-8')
    (DIR / 'index.html').write_text(indice(eps), encoding='utf-8')
    (RAIZ / 'index.html').write_text(inicio(eps), encoding='utf-8')
    (RAIZ / 'privacidade.html').write_text(texto_legal('Política de privacidade', PRIVACIDADE, 'privacidade.html'), encoding='utf-8')
    (RAIZ / 'termos.html').write_text(texto_legal('Termos de uso', TERMOS, 'termos.html'), encoding='utf-8')
    (RAIZ / '404.html').write_text(nao_encontrada(), encoding='utf-8')
    arq.write_text(json.dumps(eps, ensure_ascii=False, indent=1), encoding='utf-8')
    recente = eps[0]['publicado_em'][:10] if eps else ''
    urls = [(f'{SITE}/', recente), (f'{SITE}/episodios/', recente)] + [
        (f"{SITE}/episodios/{e['slug']}.html", e['publicado_em'][:10]) for e in eps]
    (RAIZ / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(f'<url><loc>{escape(u)}</loc>' + (f'<lastmod>{escape(d)}</lastmod>' if d else '') + '</url>'
                     for u, d in urls) + '\n</urlset>\n', encoding='utf-8')
    (RAIZ / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n', encoding='utf-8')
    print(f'{len(eps)} episódios no site')


if __name__ == '__main__':
    main(Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else None)
