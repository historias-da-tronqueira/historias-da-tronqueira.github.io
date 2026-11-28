"""Gera os pins verticais (1000×1500) de cada episódio do site, a partir da miniatura pública do YouTube.

Decisão de 28/11/2026 (Pinterest aprovado e conectado no Metricool): cada longo vira um pin que leva à página do
episódio no site. Roda depois de gerar_episodios.py; só gera o que falta. Escreve pins/pins.json com o que a
rotina de agendamento precisa (imagem, título, link, descrição curta).
"""
import io
import json
import textwrap
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

SITE = 'https://historias-da-tronqueira.github.io'
RAIZ = Path(__file__).resolve().parents[1]
DIR = RAIZ / 'pins'
FONTES = Path(__file__).resolve().parent / 'fontes'
L, A = 1000, 1500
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


def main():
    DIR.mkdir(exist_ok=True)
    acervo = json.loads((RAIZ / 'episodios' / 'acervo.json').read_text(encoding='utf-8'))
    saida = []
    for e in acervo:
        arq = DIR / f"{e['slug']}.jpg"
        if not arq.exists():
            compor(miniatura(e['video_id']), e['titulo']).save(arq, quality=88)
        resumo = e['descricao'].split('\n\n')[0].strip()
        saida.append({'slug': e['slug'], 'video_id': e['video_id'], 'titulo': e['titulo'][:100],
                      'imagem': f"{SITE}/pins/{e['slug']}.jpg", 'link': f"{SITE}/episodios/{e['slug']}.html",
                      'descricao': resumo[:480], 'publicado_em': e['publicado_em']})
    (DIR / 'pins.json').write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(saida)} pins')


if __name__ == '__main__':
    main()
