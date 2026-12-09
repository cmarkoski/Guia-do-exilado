"""Testes rápidos das funções sem interface. Rode com: python testes.py"""
import base64
import io
import json
import unittest
import xml.etree.ElementTree as ET
import zlib
from urllib.error import HTTPError

from Atualizacao import ASSET, parse_version
from Comparar import line_stats, piece_lines, upgrade_report
import ImportarBuild
from ImportarBuild import build_link, download_build, import_build, mod_signature, pob_skills
from Perfis import (add_imported, delete_profile, headline, price_total, rename_profile, summary_cards,
                    summary_note)
from Itens import compare_affixes, normalize, read_item, recommendation, roll_gap
from LogCampanha import CampaignLog
from Mercado import Market, listing_summary, trade_bounds, weapon_filters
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


BUILD_XML = """<PathOfBuilding2>
<Build level="92" className="Ranger" ascendClassName="Deadeye" mainSocketGroup="1">
  <PlayerStat stat="Life" value="2350.4"/>
  <PlayerStat stat="EnergyShield" value="120"/>
  <PlayerStat stat="Spirit" value="100"/>
  <PlayerStat stat="FireResist" value="75"/>
  <PlayerStat stat="ColdResist" value="61"/>
  <PlayerStat stat="LightningResist" value="75"/>
  <PlayerStat stat="ChaosResist" value="-12"/>
  <PlayerStat stat="Evasion" value="8000"/>
  <PlayerStat stat="FullDPS" value="0"/>
  <PlayerStat stat="CombinedDPS" value="154321.7"/>
  <PlayerStat stat="TotalEHP" value="nan"/>
</Build>
<Items activeItemSet="1">
<Item id="1">Rarity: RARE
Doom Track
Rawhide Boots
Implicits: 0
+80 to maximum Life
30% increased Movement Speed
+40% to Cold Resistance
</Item>
<ItemSet id="1" title="Lv 1-30"><Slot name="Boots" itemId="1"/></ItemSet>
</Items>
</PathOfBuilding2>"""


def codigo(xml):
    return base64.urlsafe_b64encode(zlib.compress(xml.encode())).decode()


class Resposta(io.BytesIO):
    def __init__(self, corpo, url="https://pobb.in/pob/teste"):
        super().__init__(corpo)
        self.url = url

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class LinksDeBuild(unittest.TestCase):
    def tearDown(self):
        ImportarBuild._retry_until.clear()

    def test_converte_cada_site(self):
        casos = {
            "https://pobb.in/AbC-12_x": "https://pobb.in/pob/AbC-12_x",
            "pobb.in/AbC": "https://pobb.in/pob/AbC",
            "https://poe.ninja/poe2/pob/1a2b": "https://poe.ninja/poe2/pob/raw/1a2b",
            "https://pastebin.com/XyZ123": "https://pastebin.com/raw/XyZ123",
            "https://maxroll.gg/poe2/pob/k9z": "https://maxroll.gg/poe2/api/pob/k9z",
            "https://pob.codes/b/Qw3": "https://api.pob.codes/Qw3/raw",
            "https://poe2db.tw/pob/77ab": "https://poe2db.tw/pob/77ab/raw",
            "https://www.pobb.in/AbC/": "https://pobb.in/pob/AbC",
        }
        for link, esperado in casos.items():
            self.assertEqual(build_link(link), esperado, link)

    def test_id_so_ascii_e_sem_palavras_de_caminho(self):
        for link in ("https://pobb.in/çãoé", "https://pobb.in/raw", "https://pobb.in/u", "https://pobb.in/pob",
                     "https://pastebin.com/raw", "https://poe2db.tw/pob/raw", "https://pobb.in/u/conta"):
            with self.assertRaises(ValueError, msg=link):
                build_link(link)

    def test_redirecionamento_para_outro_site(self):
        abrir = lambda pedido, timeout: Resposta(b"abc", url="https://exemplo.com/pob")
        with self.assertRaisesRegex(ValueError, "redirecionou"):
            download_build("https://pobb.in/pob/x1", opener=abrir)
        abrir = lambda pedido, timeout: Resposta(b"abc", url="http://pobb.in/pob/x1")
        with self.assertRaisesRegex(ValueError, "redirecionou"):
            download_build("https://pobb.in/pob/x1", opener=abrir)

    def test_pagina_html_no_lugar_do_codigo(self):
        abrir = lambda pedido, timeout: Resposta(b"<!doctype html><html><body>login</body></html>")
        with self.assertRaisesRegex(ValueError, "página"):
            download_build("https://pobb.in/pob/x2", opener=abrir)
        xml = b'<?xml version="1.0"?>\n<PathOfBuilding2></PathOfBuilding2>'
        self.assertIn("PathOfBuilding2", download_build("https://pobb.in/pob/x3", opener=lambda p, timeout: Resposta(xml)))

    def test_codigo_colado_nao_e_link(self):
        self.assertIsNone(build_link(codigo("<PathOfBuilding2/>")))
        self.assertIsNone(build_link("<PathOfBuilding2/>"))

    def test_link_de_personagem_do_poe_ninja_recusado(self):
        with self.assertRaisesRegex(ValueError, "Copy PoB code"):
            build_link("https://poe.ninja/poe2/builds/dawn/character/Conta/Personagem")

    def test_link_desconhecido_recusado(self):
        with self.assertRaisesRegex(ValueError, "não reconhecido"):
            build_link("https://exemplo.com/build/123")
        with self.assertRaises(ValueError):
            import_build("https://exemplo.com/build/123", "Teste")

    def test_baixa_e_importa(self):
        pedidos = []

        def abrir(pedido, timeout):
            pedidos.append((pedido, timeout))
            return Resposta(codigo(BUILD_XML).encode())

        texto = download_build("https://pobb.in/pob/teste-ok", opener=abrir)
        self.assertIn("GuiaDoExilado", pedidos[0][0].get_header("User-agent"))
        self.assertTrue(pedidos[0][1])
        perfil = import_build(texto, "Deadeye")["Deadeye"]
        self.assertEqual(perfil["summary"]["ascendancy"], "Deadeye")

    def test_429_respeita_retry_after(self):
        chamadas = []

        def limitado(pedido, timeout):
            chamadas.append(pedido)
            raise HTTPError(pedido.full_url, 429, "Too Many Requests", {"Retry-After": "30"}, None)

        relogio = lambda: 1000.0
        with self.assertRaisesRegex(ValueError, "30 s"):
            download_build("https://pastebin.com/raw/limite", opener=limitado, clock=relogio)
        with self.assertRaisesRegex(ValueError, "pausa"):
            download_build("https://pastebin.com/raw/outro", opener=limitado, clock=relogio)
        self.assertEqual(len(chamadas), 1)

    def test_resposta_grande_demais(self):
        import ImportarBuild
        original = ImportarBuild.MAX_BYTES
        ImportarBuild.MAX_BYTES = 10
        try:
            with self.assertRaisesRegex(ValueError, "grande"):
                download_build("https://poe2db.tw/pob/x/raw", opener=lambda pedido, timeout: Resposta(b"x" * 50))
        finally:
            ImportarBuild.MAX_BYTES = original


class ResumoDaBuild(unittest.TestCase):
    def test_le_build_e_playerstat(self):
        perfil = import_build(codigo(BUILD_XML), "Arqueiro")["Arqueiro"]
        resumo = perfil["summary"]
        self.assertEqual((resumo["level"], resumo["class"], resumo["ascendancy"]), (92, "Ranger", "Deadeye"))
        self.assertAlmostEqual(resumo["stats"]["life"], 2350.4)
        self.assertEqual(resumo["stats"]["chaos"], -12)
        self.assertEqual(resumo["dps_source"], "CombinedDPS")
        self.assertNotIn("TotalEHP", resumo["stats"])
        self.assertEqual(perfil["stage"], "Lv 1-30")
        self.assertEqual(headline(perfil), "Ranger · Deadeye · Nível 92 · Etapa: Lv 1-30")

    def test_resumo_so_no_conjunto_ativo(self):
        xml = BUILD_XML.replace('<Items activeItemSet="1">', '<Items activeItemSet="2">').replace(
            '<ItemSet id="1" title="Lv 1-30"><Slot name="Boots" itemId="1"/></ItemSet>',
            '<ItemSet id="1" title="Lv 1-30"><Slot name="Boots" itemId="1"/></ItemSet>'
            '<ItemSet id="2" title="Endgame"><Slot name="Boots" itemId="1"/></ItemSet>')
        perfis = import_build(xml, "B")
        endgame = next(perfil for perfil in perfis.values() if perfil["stage"] == "Endgame")
        inicio = next(perfil for perfil in perfis.values() if perfil["stage"] == "Lv 1-30")
        self.assertEqual(endgame["summary"]["from_stage"], "Endgame")
        self.assertIn("Endgame", summary_note(endgame))
        self.assertNotIn("summary", inicio)
        self.assertIn("conjunto ativo", summary_note(inicio))

    def test_sem_playerstat_continua_importando(self):
        xml = BUILD_XML.split("<Build", 1)[0] + BUILD_XML.split("</Build>", 1)[1]
        perfil = import_build(xml, "Sem resumo")["Sem resumo"]
        self.assertNotIn("summary", perfil)
        self.assertEqual(summary_cards(perfil.get("summary")), [])
        self.assertEqual(headline({"guide": ["texto"]}), "")

    def test_build_sem_ascendencia_nem_stats(self):
        perfil = import_build('<PathOfBuilding2><Build level="1" className="Witch" ascendClassName="None"/>'
                              '<Skills><Skill><Gem nameSpec="Spark"/></Skill></Skills></PathOfBuilding2>', "B")["B"]
        self.assertEqual(perfil["summary"], {"level": 1, "class": "Witch"})

    def test_cartoes_destacam_resistencia_baixa(self):
        cartoes = dict(summary_cards({"stats": {"fire": 75, "cold": 61, "chaos": -12, "life": 2350}}))
        resistencias = {rotulo: alerta for rotulo, _, alerta in cartoes["Resistências"]}
        self.assertEqual(resistencias, {"Fogo": False, "Gelo": True, "Caos": False})
        self.assertEqual(cartoes["Vida e recursos"][0][1], "2.350")


PECA = {"slot": "Boots", "name": "Doom Track", "base": "Rawhide Boots", "rarity": "rare",
        "detail": "Rarity: RARE\nDoom Track\nRawhide Boots\nImplicits: 1\n+10% to Chaos Resistance\n"
                  "+80 to maximum Life\n30% increased Movement Speed\n+40% to Cold Resistance",
        "affixes": ["+80 to maximum Life", "30% increased Movement Speed", "+40% to Cold Resistance"]}


class IssoEUpgrade(unittest.TestCase):
    def test_ganha_e_perde(self):
        relatorio = upgrade_report(BOTAS, PECA)
        self.assertIn("Mana +45", relatorio["gains"])
        self.assertIn("Res. fogo +28%", relatorio["gains"])
        self.assertIn("Vida −35", relatorio["losses"])
        self.assertIn("Res. gelo −40%", relatorio["losses"])
        self.assertIn("Res. caos −10%", relatorio["losses"])
        self.assertEqual(relatorio["missing"], ["+40% to Cold Resistance"])

    def test_todas_as_resistencias_vao_para_as_tres(self):
        self.assertEqual(line_stats("+12(10-15)% to all Elemental Resistances"),
                         {"fire": 12, "cold": 12, "lightning": 12})
        self.assertEqual(line_stats("+20% to Fire and Lightning Resistances"), {"fire": 20, "lightning": 20})
        self.assertEqual(line_stats("+15 to Strength and Intelligence (rune)"), {"str": 15, "int": 15})
        self.assertEqual(line_stats("+30% de Resistência a Fogo"), {"fire": 30})
        self.assertEqual(line_stats("Armour: 120"), {})

    def test_mesma_peca_nao_ganha_nem_perde(self):
        copia = "Item Class: Boots\nRarity: Rare\nDoom Track\nRawhide Boots\n--------\n" + \
                "+10% to Chaos Resistance (implicit)\n--------\n" + "\n".join(PECA["affixes"])
        relatorio = upgrade_report(copia, PECA)
        self.assertEqual((relatorio["gains"], relatorio["losses"], relatorio["missing"]), ([], [], []))

    def test_unico_com_faixas_nao_da_falso_upgrade(self):
        unico = {"slot": "Ring 1", "name": "Anel Teste", "base": "Gold Ring", "rarity": "unique", "affixes": [],
                 "detail": "Rarity: UNIQUE\nAnel Teste\nGold Ring\nSelected Variant: 2\nImplicits: 0\n"
                           "+(10-20) to maximum Life\n+(30-40)% to Fire Resistance\n"
                           "{variant:1}+(5-8)% to Cold Resistance\n{variant:2,3}{range:1}+(5-8) to Strength"}
        self.assertEqual(piece_lines(unico), ["+15 to maximum Life", "+35% to Fire Resistance", "{variant:2,3}{range:1}+8 to Strength"])
        copia = ("Item Class: Rings\nRarity: Unique\nAnel Teste\nGold Ring\n--------\n"
                 "+15(10-20) to maximum Life\n+35(30-40)% to Fire Resistance\n+8(5-8) to Strength\n")
        relatorio = upgrade_report(copia, unico)
        self.assertEqual((relatorio["gains"], relatorio["losses"]), ([], []))

    def test_variante_depois_de_tags_e_roll_negativo(self):
        unico = {"slot": "Ring 1", "name": "Anel", "rarity": "unique",
                 "detail": "Rarity: UNIQUE\nAnel\nGold Ring\nSelected Variant: 2\nSelected Alt Variant: 3\nImplicits: 0\n"
                           "{tags:life}{variant:1}+50 to maximum Life\n{tags:mana}{variant:3}+20 to maximum Mana\n"
                           "{range:0}+(-10-10)% to Fire Resistance"}
        linhas = piece_lines(unico)
        self.assertEqual([line_stats(linha) for linha in linhas], [{"mana": 20}, {"fire": -10}])

    def test_talisman_e_arma(self):
        copia = BOTAS.replace("Item Class: Boots", "Item Class: Talismans")
        self.assertTrue(upgrade_report(copia, dict(PECA, slot="Weapon 1"))["slot_ok"])
        self.assertFalse(upgrade_report(copia, dict(PECA, slot="Charm 1"))["slot_ok"])

    def test_slot_diferente(self):
        relatorio = upgrade_report(BOTAS, dict(PECA, slot="Ring 1"))
        self.assertFalse(relatorio["slot_ok"])
        self.assertEqual(relatorio["category"], "Boots")
        self.assertTrue(upgrade_report(BOTAS, PECA)["slot_ok"])

    def test_dica_do_build_planner_nao_compara(self):
        self.assertIsNone(upgrade_report(BOTAS, {"slot": "Boots", "name": "x", "detail": "Procure vida", "affixes": []}))


class GerenciarBuilds(unittest.TestCase):
    def test_renomeia_mantendo_ordem(self):
        perfis = {"A": {"n": 1}, "B": {"n": 2}, "C": {"n": 3}}
        atualizados, nome = rename_profile(perfis, "B", "  Nova   build ", {"Manual"})
        self.assertEqual((list(atualizados), nome), (["A", "Nova build", "C"], "Nova build"))

    def test_nao_renomeia_embutida_nem_repete_nome(self):
        perfis = {"A": {}, "B": {}}
        for antigo, novo in (("Exemplo", "X"), ("A", "B"), ("A", "Manual"), ("A", "   ")):
            with self.assertRaises(ValueError):
                rename_profile(perfis, antigo, novo, {"Manual", "Exemplo"})

    def test_apaga_so_as_do_usuario(self):
        self.assertEqual(delete_profile({"A": {}, "B": {}}, "A"), {"B": {}})
        with self.assertRaises(ValueError):
            delete_profile({"A": {}}, "Exemplo")

    def test_importacao_nao_sobrescreve(self):
        atualizados, primeira = add_imported({"Build": {"v": 1}}, {"Build": {"v": 2}, "Manual": {"v": 3}},
                                             {"Manual"})
        self.assertEqual(primeira, "Build (2)")
        self.assertEqual(atualizados["Build"], {"v": 1})
        self.assertEqual(atualizados["Manual (2)"], {"v": 3})

    def test_total_de_precos(self):
        self.assertEqual(price_total([(3.0, "Exalted"), (None, "Exalted"), (2.5, "Exalted")]), (5.5, "Exalted", 2))
        self.assertIsNone(price_total([(1.0, "Exalted"), (1.0, "Divine")]))
        self.assertIsNone(price_total([]))


class MercadoComPausa(unittest.TestCase):
    def test_429_em_unique_prices_nao_repete_a_chamada(self):
        chamadas = []

        def limitado(pedido, timeout):
            chamadas.append(pedido.full_url)
            raise HTTPError(pedido.full_url, 429, "Too Many Requests", {"Retry-After": "120"}, None)

        mercado = Market(opener=limitado, clock=lambda: 50.0)
        pecas = [{"slot": "Ring 1", "name": "A", "rarity": "unique"}, {"slot": "Belt", "name": "B", "rarity": "unique"}]
        with self.assertRaisesRegex(ValueError, "120 s"):
            mercado.unique_prices(pecas, "Standard")
        with self.assertRaisesRegex(ValueError, "pausa"):
            mercado.unique_prices(pecas, "Standard")
        self.assertEqual(len(chamadas), 1)

    def test_so_a_tabela_do_slot_e_falha_em_cache(self):
        urls = []
        respostas = {
            "leagues": [{"id": "std", "name": "Standard"}],
            "type=Currency": {"core": {"primary": "exalted", "items": [{"id": "exalted", "name": "Exalted Orb"}]},
                              "lines": []},
            "type=UniqueAccessories": {"lines": [{"name": "A", "primaryValue": 3}]},
        }

        def abrir(pedido, timeout):
            urls.append(pedido.full_url)
            chave = next((chave for chave in respostas if pedido.full_url.endswith(chave)), None)
            if chave is None:
                raise OSError("sem rede")
            return Resposta(json.dumps(respostas[chave]).encode())

        mercado = Market(opener=abrir, clock=lambda: 10.0)
        precos = mercado.unique_prices([{"slot": "Ring 1", "name": "A", "rarity": "unique"}], "Standard")
        self.assertEqual(precos, {"A": (3, "Exalted Orb")})
        self.assertFalse(any("UniqueWeapons" in url or "UniqueArmours" in url for url in urls))
        antes = len(urls)
        for _ in range(2):
            with self.assertRaises(ValueError):
                mercado.unique_prices([{"slot": "Helmet", "name": "C", "rarity": "unique"}], "Standard")
        self.assertEqual(len(urls), antes + 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
