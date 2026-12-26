"""Gera os pins verticais (1000×1500) de cada episódio do site, a partir da miniatura pública do YouTube.

Decisão de 28/11/2026 (Pinterest aprovado e conectado no Metricool): cada longo vira um pin que leva à página do
episódio no site. Roda depois de gerar_episodios.py; só gera o que falta. Escreve pins/pins.json com o que a
rotina de agendamento precisa (imagem, título, link, descrição curta).

25/12/2026: escreve também pins/feed.xml. O Pinterest publica sozinho o que entra num feed RSS do site reivindicado
(help.pinterest.com, "Auto-publish Pins from your RSS feed"), sem API, sem intermediário e sem a cota de 20 posts por
mês do Metricool. O feed solta os atrasados aos poucos (POR_DIA), a partir da data em ferramentas/feed_pinterest.json;
enquanto "inicio" for null, ficam só os 2 mais antigos, para a ligação não virar uma rajada de pins.
O feed não tem campo de rótulo de IA: a imagem leva a marca do IPTC que o Pinterest lê para pôr o rótulo dele.
"""
import io
import json
import re
import textwrap
import urllib.request
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as _escape, quoteattr

from PIL import Image, ImageDraw, ImageFont, ImageFilter

SITE = 'https://historias-da-tronqueira.github.io'
RAIZ = Path(__file__).resolve().parents[1]
DIR = RAIZ / 'pins'
FONTES = Path(__file__).resolve().parent / 'fontes'
L, A = 1000, 1500
POR_DIA = 2
CREME, OURO, FUNDO = (242, 235, 221), (232, 163, 61), (16, 12, 10)


def miniatura(video_id: str) -> Image.Image:
    for q in ('maxresdefault', 'sddefault', 'hqdefault'):
        try:
            req = urllib.request.Request(f'https://i.ytimg.com/vi/{video_id}/{q}.jpg', headers={'User-Agent': 'Mozilla/5.0'})
            return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert('RGB')
        except Exception:
            continue
    raise RuntimeError(f'sem miniatura para {video_id}')


def compor(mini: Image.Image, titulo: str) -> Image.Image:
    img = Image.new('RGB', (L, A), FUNDO)
    # fundo: a própria miniatura, ampliada, desfocada e escura
    fundo = mini.resize((int(A * mini.width / mini.height), A)).filter(ImageFilter.GaussianBlur(28))
    fundo = fundo.crop(((fundo.width - L) // 2, 0, (fundo.width - L) // 2 + L, A)).point(lambda v: int(v * 0.35))
    img.paste(fundo)
    m = mini.resize((L, int(L * mini.height / mini.width)))
    img.paste(m, (0, 140))
    d = ImageDraw.Draw(img)
    f_marca = ImageFont.truetype(str(FONTES / 'CormorantGaramond.ttf'), 52)
    f_tit = ImageFont.truetype(str(FONTES / 'CormorantGaramond.ttf'), 92)
    f_pe = ImageFont.truetype(str(FONTES / 'Montserrat-Variable.ttf'), 36)

    def centro(t, f, y, cor):
        d.text(((L - d.textlength(t, font=f)) / 2, y), t, font=f, fill=cor)

    centro('HISTÓRIAS DA TRONQUEIRA', f_marca, 60, CREME)
    linhas = textwrap.wrap(titulo, 21)[:5]
    topo, base = 140 + m.height, A - 110
    bloco = len(linhas) * 108 + 120
    y = topo + max(40, (base - topo - bloco) // 2)
    for ln in linhas:
        centro(ln, f_tit, y, CREME)
        y += 108
    d.line([(250, y + 30), (750, y + 30)], fill=OURO, width=4)
    centro('História completa, com fontes', f_pe, y + 60, OURO)
    centro('Narração e imagens geradas com IA', ImageFont.truetype(str(FONTES / 'Montserrat-Variable.ttf'), 26),
           A - 70, (190, 180, 165))
    return img


MARCA_IA = (b'http://ns.adobe.com/xap/1.0/\x00<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>'
            b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            b'<rdf:Description rdf:about="" xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
            b'Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"/>'
            b'</rdf:RDF></x:xmpmeta><?xpacket end="w"?>')


def marcar_ia(jpeg: bytes) -> bytes:
    """Põe a marca de IA do IPTC num JPEG, sem mexer na imagem. Se já tem, devolve igual."""
    if jpeg[:2] != b'\xff\xd8':
        raise ValueError('não é JPEG')
    if b'trainedAlgorithmicMedia' in jpeg:
        return jpeg
    pos = 2
    if jpeg[2:4] == b'\xff\xe0':                       # o APP0 (JFIF) tem de continuar em primeiro
        pos = 4 + int.from_bytes(jpeg[4:6], 'big')
    return jpeg[:pos] + b'\xff\xe1' + (len(MARCA_IA) + 2).to_bytes(2, 'big') + MARCA_IA + jpeg[pos:]


def escape(t: str) -> str:
    return _escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', t))       # caractere de controle quebra o XML


def itens_do_feed(pins: list, ja_no_pinterest: set, inicio: date | None, hoje: date) -> list:
    """O que o feed mostra hoje: atrasados, POR_DIA de cada vez, e tudo o que estreou depois de ligado.

    A janela anda sobre a lista inteira e só depois saem os que já estão no Pinterest: assim, anotar pins publicados em
    ja_no_pinterest não solta os seguintes de uma vez."""
    todos = sorted(pins, key=lambda p: (p['publicado_em'], p['slug']))
    if inicio is None:
        mostra = todos[:2 * POR_DIA]
    else:
        velhos = [p for p in todos if p['publicado_em'][:10] < inicio.isoformat()]
        novos = [p for p in todos if p['publicado_em'][:10] >= inicio.isoformat()]
        mostra = velhos[:(max(0, (hoje - inicio).days) + 2) * POR_DIA] + novos
    return [p for p in mostra if p['slug'] not in ja_no_pinterest]


def montar_feed(itens: list, tamanho) -> str:
    linhas = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0"><channel>',
              '<title>Histórias da Tronqueira: episódios</title>', f'<link>{SITE}/episodios/</link>',
              '<description>Um pin por episódio, com link para a página da história.</description>',
              '<language>pt-br</language>']
    for p in itens:
        quando = format_datetime(datetime.fromisoformat(p['publicado_em']))
        linhas.append(f"<item><title>{escape(p['titulo'])}</title><link>{escape(p['link'])}</link>"
                      f"<guid isPermaLink=\"true\">{escape(p['link'])}</guid><pubDate>{quando}</pubDate>"
                      f"<description>{escape(p['descricao'])}</description>"
                      f"<enclosure url={quoteattr(p['imagem'])} type=\"image/jpeg\" length=\"{tamanho(p)}\"/></item>")
    return '\n'.join(linhas + ['</channel></rss>']) + '\n'


def main():
    DIR.mkdir(exist_ok=True)
    acervo = json.loads((RAIZ / 'episodios' / 'acervo.json').read_text(encoding='utf-8'))
    saida = []
    for e in acervo:
        arq = DIR / f"{e['slug']}.jpg"
        if not arq.exists():
            compor(miniatura(e['video_id']), e['titulo']).save(arq, quality=88)
        cru = arq.read_bytes()
        if marcar_ia(cru) != cru:
            arq.write_bytes(marcar_ia(cru))
        resumo = e['descricao'].split('\n\n')[0].strip()
        saida.append({'slug': e['slug'], 'video_id': e['video_id'], 'titulo': e['titulo'][:100],
                      'imagem': f"{SITE}/pins/{e['slug']}.jpg", 'link': f"{SITE}/episodios/{e['slug']}.html",
                      'descricao': resumo[:480], 'publicado_em': e['publicado_em']})
    (DIR / 'pins.json').write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
    cfg = json.loads((Path(__file__).resolve().parent / 'feed_pinterest.json').read_text(encoding='utf-8'))
    inicio = date.fromisoformat(cfg['inicio']) if cfg.get('inicio') else None
    hoje = datetime.now(timezone(timedelta(hours=-3))).date()
    feed = itens_do_feed(saida, set(cfg['ja_no_pinterest']), inicio, hoje)
    (DIR / 'feed.xml').write_text(montar_feed(feed, lambda p: (DIR / f"{p['slug']}.jpg").stat().st_size), encoding='utf-8')
    print(f'{len(saida)} pins; {len(feed)} no feed do Pinterest')


if __name__ == '__main__':
    main()
