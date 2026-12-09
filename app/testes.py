"""Testes rápidos das funções sem interface. Rode com: python testes.py"""
import unittest
import xml.etree.ElementTree as ET

from Atualizacao import ASSET, parse_version
from ImportarBuild import import_build, mod_signature, pob_skills
from Itens import compare_affixes, normalize, read_item, recommendation, roll_gap
from LogCampanha import CampaignLog
from Mercado import listing_summary, trade_bounds, weapon_filters
from PlanejarCraft import budget_summary, evaluate

BOTAS = """Item Class: Boots
Rarity: Rare
Doom Track
Rawhide Boots
--------
Evasion Rating: 60
--------
Item Level: 78
--------
{ Prefix Modifier "Hare's" (Tier: 3) — Speed }
25(20-25)% increased Movement Speed
{ Prefix Modifier "Healthy" (Tier: 5) — Life }
+45(40-49) to maximum Life
{ Prefix Modifier "Blue" (Tier: 5) — Mana }
+45(40-49) to maximum Mana
{ Suffix Modifier "of the Kiln" (Tier: 4) — Elemental, Fire, Resistance }
+28(26-30)% to Fire Resistance
"""


def metas(*linhas):
    return [normalize(linha) for linha in linhas]


class LeituraDoItem(unittest.TestCase):
    def test_le_classe_raridade_e_afixos(self):
        categoria, raridade, bloqueado, mods = read_item(BOTAS)
        self.assertEqual((categoria, raridade, bloqueado), ("Boots", "rare", False))
        self.assertEqual(len(mods), 4)
        self.assertEqual(mods[0][0], "Prefixo · T3")
        self.assertEqual(mods[3][0], "Sufixo · T4")

    def test_item_corrompido_fica_bloqueado(self):
        self.assertTrue(read_item(BOTAS + "--------\nCorrupted\n")[2])

    def test_texto_qualquer_nao_e_item(self):
        self.assertIsNone(read_item("olá, mundo"))


class Recomendacao(unittest.TestCase):
    def test_avisa_que_prefixos_estao_completos(self):
        texto = recommendation(read_item(BOTAS), metas("increased Movement Speed", "to Cold Resistance"), 0, 6)
        self.assertIn("Exalted Orb", texto)
        self.assertIn("Prefixos completos", texto)
        self.assertIn("Faltam 1 meta", texto)

    def test_metas_completas(self):
        texto = recommendation(read_item(BOTAS), metas("increased Movement Speed", "to maximum Life"), 0, 6)
        self.assertIn("já aparecem", texto)

    def test_limite_de_tentativas(self):
        self.assertIn("Limite", recommendation(read_item(BOTAS), metas("to maximum Life"), 6, 6))


class Comparacao(unittest.TestCase):
    def test_roll_abaixo_da_meta(self):
        self.assertEqual(roll_gap("+45(40-49) to maximum Life", "+80 to maximum Life"), (45.0, 80.0, ""))

    def test_compara_por_tipo_de_afixo(self):
        _, _, _, mods = read_item(BOTAS)
        resultado = dict(compare_affixes(mods, ["+80 to maximum Life", "+40% to Cold Resistance"]))
        self.assertIsNotNone(resultado["+80 to maximum Life"])
        self.assertIsNone(resultado["+40% to Cold Resistance"])

    def test_assinatura_ignora_valores(self):
        self.assertEqual(mod_signature("+45(40-49) to maximum Life"), mod_signature("+12 to maximum Life"))


class ImportacaoPoB(unittest.TestCase):
    def test_conjuntos_de_habilidades_mantem_o_titulo(self):
        xml = ET.fromstring('<PathOfBuilding2><Skills activeSkillSet="2">'
                            '<SkillSet id="1" title="Mapas"><Skill><Gem nameSpec="Poisonburst Arrow"/></Skill></SkillSet>'
                            '<SkillSet id="2" title="Chefes"><Skill><Gem nameSpec="Gas Arrow"/></Skill></SkillSet>'
                            '</Skills></PathOfBuilding2>')
        self.assertEqual([conjunto["name"] for conjunto in pob_skills(xml)], ["Chefes", "Mapas"])

    def test_recusa_xml_com_entidades(self):
        with self.assertRaises(ValueError):
            import_build('<!DOCTYPE x [<!ENTITY a "b">]><PathOfBuilding2/>', "Teste")

    def test_recusa_link_da_pagina(self):
        with self.assertRaises(ValueError):
            import_build("https://poe.ninja/poe2/builds", "Teste")


class Mercado(unittest.TestCase):
    def test_faixa_de_anuncios(self):
        self.assertIn("mediana 3", listing_summary("2 3 4,5"))

    def test_limites_invalidos(self):
        with self.assertRaises(ValueError):
            trade_bounds("10", "5")

    def test_dps_da_arma(self):
        arco = "Item Class: Bows\nAttacks per Second: 1.20\nPhysical Damage: 10-20\n--------\n"
        filtros = dict((chave.rsplit(":", 1)[-1], valor) for chave, _, valor in weapon_filters(arco))
        self.assertAlmostEqual(filtros["pdps"], 18.0)


class Planejamento(unittest.TestCase):
    def test_exalted_sem_vaga_no_lado(self):
        self.assertIn("Sem vaga", evaluate(read_item(BOTAS), BOTAS, "Exalted", "Prefixo", None, set()))

    def test_orcamento_acima_do_teto(self):
        self.assertIn("ultrapassa", budget_summary("8", "3", "", "10", "Exalted"))


class Atualizacao(unittest.TestCase):
    def test_compara_versoes(self):
        self.assertGreater(parse_version("v1.0.10"), parse_version("1.0.9"))
        self.assertIsNone(parse_version("beta"))

    def test_reconhece_so_o_instalador(self):
        self.assertTrue(ASSET.fullmatch("GuiaDoExilado-Setup-1.2.3.exe"))
        self.assertIsNone(ASSET.fullmatch("GuiaDoExilado-Setup-1.2.3.exe.zip"))


class LogDoJogo(unittest.TestCase):
    def test_recompensa_so_conta_na_area_certa(self):
        leitor = CampaignLog.__new__(CampaignLog)
        leitor.zone, leitor.character = "", "Markinho"
        leitor.parse("2026/12/09 10:00:00 1 2 [INFO Client 1] : You have entered Clearfell.")
        evento = leitor.parse("2026/12/09 10:05:00 1 2 [INFO Client 1] : Markinho has received +10% to Cold Resistance")
        self.assertEqual(evento, ("reward", "Markinho", (0, 0)))
        leitor.parse("2026/12/09 10:06:00 1 2 [INFO Client 1] : You have entered Grelwood.")
        self.assertIsNone(leitor.parse("2026/12/09 10:07:00 1 2 [INFO Client 1] : Markinho has received +10% to Cold Resistance"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
