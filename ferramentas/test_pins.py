"""Feed do Pinterest e marca de IA dos pins, sem rede."""
import io
import unittest
import xml.etree.ElementTree as ET
from datetime import date

from PIL import Image, ImageChops

import gerar_pins as g


def pin(n, dia):
    return {'slug': f's{n}', 'titulo': f'Título {n} & "aspas" <b>', 'link': f'{g.SITE}/episodios/s{n}.html',
            'imagem': f'{g.SITE}/pins/s{n}.jpg', 'descricao': 'Quem é? A & B', 'publicado_em': f'{dia}T22:00:00+00:00'}


PINS = [pin(n, f'2026-12-{n:02d}') for n in range(9, 0, -1)]


class Feed(unittest.TestCase):
    def nomes(self, inicio, hoje, fora=()):
        return [p['slug'] for p in g.itens_do_feed(PINS, set(fora), inicio, hoje)]

    def test_antes_de_ligar_so_os_dois_mais_antigos_que_faltam(self):
        self.assertEqual(self.nomes(None, date(2026, 12, 20), {'s1', 's2'}), ['s3', 's4'])

    def test_atrasados_aos_poucos_e_estreia_nova_entra(self):
        i = date(2026, 12, 8)
        self.assertEqual(self.nomes(i, i), ['s1', 's2', 's3', 's4', 's8', 's9'])
        self.assertEqual(self.nomes(i, date(2026, 12, 9))[:6], ['s1', 's2', 's3', 's4', 's5', 's6'])
        self.assertEqual(len(self.nomes(i, date(2027, 2, 1))), 9)

    def test_nunca_tira_do_feed_o_que_ja_mostrou(self):
        i = date(2026, 12, 8)
        self.assertLessEqual(set(self.nomes(None, i)), set(self.nomes(i, i)))

    def test_anotar_os_publicados_nao_solta_os_seguintes_de_uma_vez(self):
        i = date(2026, 12, 9)
        antes = self.nomes(i, i)
        self.assertEqual(self.nomes(i, i, antes), [])

    def test_caractere_de_controle_nao_quebra_o_xml(self):
        ET.fromstring(g.montar_feed([{**PINS[0], 'descricao': 'a\x0bb', 'imagem': 'https://x/"a".jpg'}], lambda p: 1))

    def test_xml_valido_com_uma_imagem_por_item(self):
        x = ET.fromstring(g.montar_feed(PINS, lambda p: 10))
        itens = x.findall('./channel/item')
        self.assertEqual(len(itens), 9)
        for i in itens:
            self.assertEqual(len(i.findall('enclosure')), 1)
            self.assertTrue(i.findtext('link').startswith(g.SITE))

    def test_marca_de_ia_nao_muda_a_imagem_e_nao_repete(self):
        b = io.BytesIO()
        Image.new('RGB', (60, 90), (200, 80, 20)).save(b, 'JPEG')
        m = g.marcar_ia(b.getvalue())
        self.assertEqual(g.marcar_ia(m), m)
        a, c = Image.open(io.BytesIO(b.getvalue())), Image.open(io.BytesIO(m))
        self.assertIsNone(ImageChops.difference(a, c).getbbox())
        self.assertIn(b'trainedAlgorithmicMedia', c.info.get('xmp', b''))


if __name__ == '__main__':
    unittest.main()
