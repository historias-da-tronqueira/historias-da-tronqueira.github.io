"""Baixa do motor o áudio dos episódios que já estrearam (21/12/2026).

O motor (historias-da-tronqueira/motor) extrai o áudio de cada longo depois da estreia no YouTube e o deixa num
release público `podcast-EP-XXXX`, com o mp3 e os dados do feed. Aqui só copiamos o que ainda falta em
podcast/audio e podcast/episodios; o gerar_podcast.py monta o feed a seguir.
"""
import json
import os
import re
import urllib.request
from pathlib import Path

MOTOR = 'historias-da-tronqueira/motor'
RAIZ = Path(__file__).resolve().parents[1]
EP = re.compile(r'^podcast-(EP-\d{4})$')
LIMITE = 60 * 1024 * 1024      # um episódio de 7 min tem uns 4 MB


def _abrir(url: str, binario=False):
    req = urllib.request.Request(url, headers={'User-Agent': 'historias-da-tronqueira-site'})
    if os.environ.get('GITHUB_TOKEN') and url.startswith('https://api.github.com/'):
        req.add_header('Authorization', f"Bearer {os.environ['GITHUB_TOKEN']}")
    if binario:
        req.add_header('Accept', 'application/octet-stream')
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(LIMITE + 1)


def faltam(releases: list, audio: Path) -> list:
    out = []
    for r in releases:
        m = EP.match(r.get('tag_name', ''))
        if not m or (audio / f'{m.group(1)}.mp3').exists():
            continue
        nomes = {a['name']: a['url'] for a in r.get('assets', [])}
        ep = m.group(1)
        if f'{ep}.mp3' in nomes and f'{ep}.json' in nomes:
            out.append((ep, nomes[f'{ep}.mp3'], nomes[f'{ep}.json']))
    return sorted(out)


def main():
    audio, dados = RAIZ / 'podcast' / 'audio', RAIZ / 'podcast' / 'episodios'
    audio.mkdir(parents=True, exist_ok=True)
    dados.mkdir(parents=True, exist_ok=True)
    releases = json.loads(_abrir(f'https://api.github.com/repos/{MOTOR}/releases?per_page=100'))
    for ep, url_mp3, url_json in faltam(releases, audio):
        info = json.loads(_abrir(url_json, binario=True))
        mp3 = _abrir(url_mp3, binario=True)
        if info.get('episodio') != ep or len(mp3) > LIMITE or not mp3[:3] in (b'ID3', b'\xff\xfb', b'\xff\xf3'):
            print(f'{ep}: arquivo inesperado no release, ignorado')
            continue
        (audio / f'{ep}.mp3').write_bytes(mp3)
        (dados / f'{ep}.json').write_text(json.dumps(info, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print(f'{ep}: áudio do podcast copiado do motor ({len(mp3) // 1024} KB)')


if __name__ == '__main__':
    main()
