"""Gera o feed do podcast (podcast/feed.xml) a partir de podcast/episodios/*.json e podcast/audio/*.mp3.

Decisão de 28/11/2026: os episódios do canal também saem em áudio (Spotify, Apple Podcasts, Deezer, Amazon).
Um episódio só entra no feed depois da estreia no YouTube (19h de Brasília do dia marcado), para o podcast não
adiantar o vídeo. Roda junto com as páginas de episódio, todo dia às 23h13.
"""
import html
import json
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

SITE = 'https://historias-da-tronqueira.github.io'
RAIZ = Path(__file__).resolve().parents[1]
DIR = RAIZ / 'podcast'
TITULO = 'Histórias da Tronqueira'
# Sem aviso voluntário de IA (diretriz de 29/11) e dizendo que há ficção do canal (auditoria S14-22).
DESCRICAO = ('Mitos de orixás, exus, pombagiras e malandros, contados com fonte. Cada episódio narra uma história '
             'da tradição oral, de pesquisa publicada ou uma ficção do canal, e a descrição diz qual é, com as fontes.')
EMAIL = 'historiasdatronqueira@gmail.com'
ESTREIA_UTC = 22          # 19h em Brasília


def estreia(data: str) -> datetime:
    return datetime.fromisoformat(data).replace(hour=ESTREIA_UTC, tzinfo=timezone.utc)


def item(ep: dict) -> str:
    quando = estreia(ep['data'])
    url = f"{SITE}/podcast/audio/{ep['episodio']}.mp3"
    desc = ep['descricao']
    if ep.get('youtube'):
        desc += f"\n\nEm vídeo: https://www.youtube.com/watch?v={ep['youtube']}"
    h, r = divmod(int(ep['duracao_s']), 3600)
    m, s = divmod(r, 60)
    return f"""  <item>
   <title>{html.escape(ep['titulo'])}</title>
   <description><![CDATA[{desc.replace(']]>', ']] >')}]]></description>
   <itunes:summary><![CDATA[{desc.replace(']]>', ']] >')}]]></itunes:summary>
   <enclosure url="{url}" length="{ep['bytes']}" type="audio/mpeg"/>
   <guid isPermaLink="false">tronqueira-{ep['episodio']}</guid>
   <pubDate>{format_datetime(quando)}</pubDate>
   <itunes:duration>{h:02d}:{m:02d}:{s:02d}</itunes:duration>
   <itunes:episodeType>full</itunes:episodeType>
   <itunes:explicit>false</itunes:explicit>
  </item>"""


def feed(episodios: list, agora: datetime) -> str:
    saidos = sorted((e for e in episodios if e.get('data') and estreia(e['data']) <= agora),
                    key=lambda e: e['data'], reverse=True)
    ultimo = format_datetime(estreia(saidos[0]['data'])) if saidos else format_datetime(agora)
    itens = '\n'.join(item(e) for e in saidos)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
 <channel>
  <title>{TITULO}</title>
  <link>{SITE}/</link>
  <atom:link href="{SITE}/podcast/feed.xml" rel="self" type="application/rss+xml"/>
  <language>pt-br</language>
  <description>{html.escape(DESCRICAO)}</description>
  <itunes:summary>{html.escape(DESCRICAO)}</itunes:summary>
  <itunes:author>{TITULO}</itunes:author>
  <itunes:owner><itunes:name>{TITULO}</itunes:name><itunes:email>{EMAIL}</itunes:email></itunes:owner>
  <itunes:image href="{SITE}/podcast/capa.jpg"/>
  <image><url>{SITE}/podcast/capa.jpg</url><title>{TITULO}</title><link>{SITE}/</link></image>
  <itunes:category text="Religion &amp; Spirituality"><itunes:category text="Spirituality"/></itunes:category>
  <itunes:explicit>false</itunes:explicit>
  <itunes:type>episodic</itunes:type>
  <lastBuildDate>{ultimo}</lastBuildDate>
{itens}
 </channel>
</rss>
"""


def main():
    eps = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((DIR / 'episodios').glob('EP-*.json'))]
    eps = [e for e in eps if (DIR / 'audio' / f"{e['episodio']}.mp3").exists()]
    (DIR / 'feed.xml').write_text(feed(eps, datetime.now(timezone.utc)), encoding='utf-8')
    print(f"feed: {sum(1 for e in eps if estreia(e['data']) <= datetime.now(timezone.utc))} episódio(s) no ar de {len(eps)}")


if __name__ == '__main__':
    sys.exit(main())
