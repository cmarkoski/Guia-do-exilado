"""Testes rápidos das funções sem interface. Rode com: python testes.py"""
import base64
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from urllib.error import HTTPError

from Atualizacao import ASSET, parse_version
from Comparar import line_stats, piece_lines, upgrade_report
import ImportarBuild
from ImportarBuild import build_link, download_build, import_build, mod_signature, pob_skills
from Perfis import (add_imported, delete_profile, headline, price_total, rename_profile, summary_cards,
                    summary_note)
from Itens import compare_affixes, matches, normalize, read_item, recommendation, roll_gap
from LogCampanha import ACT_BY_NAME, REWARD_BY_TEXT, ZONE_ALIASES, CampaignLog, guide_indexes, normalized
from Mercado import Market, listing_summary, trade_bounds, weapon_filters
from PlanejarCraft import budget_summary, evaluate
from Progresso import (CAMPAIGN_KEY, act_status, character_state, compact_info, dump_progress, load_progress,
                       local_names, log_changes, missing_report, missing_summary, next_zone, quarantine, reward_kind, step_key, step_reward,
                       step_parts, step_text, update_state, validate_guide, visited_zone_key, zone_key)

GUIA = json.loads((Path(__file__).resolve().parent / "Atos.json").read_text(encoding="utf-8"))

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

    def test_fratura_na_1_0_ignora_abissais(self):
        normais = [("Prefixo", f"+{n} to maximum Life") for n in (10, 20, 30)]
        com_abissal = ("Body Armours", "rare", False, (*normais, ("Sufixo · Abissal", "+10% to Cold Resistance")))
        self.assertIn("quatro afixos fraturáveis", evaluate(com_abissal, "", "Fracturing", "Qualquer", None, set()))
        cinco = ("Body Armours", "rare", False, (*com_abissal[3], ("Sufixo", "+10% to Fire Resistance")))
        texto = evaluate(cinco, "", "Fracturing", "Qualquer", None, set())
        self.assertIn("trava um modificador", texto)
        self.assertIn("não podem ser fraturados", texto)
        fraturado = ("Body Armours", "rare", False, (("Prefixo · Fraturado", "+5 to Strength"), *cinco[3]))
        self.assertIn("sem afixo fraturado", evaluate(fraturado, "", "Fracturing", "Qualquer", None, set()))

    def test_orcamento_acima_do_teto(self):
        self.assertIn("ultrapassa", budget_summary("8", "3", "", "10", "Exalted"))


class Atualizacao(unittest.TestCase):
    def test_compara_versoes(self):
        self.assertGreater(parse_version("v1.0.10"), parse_version("1.0.9"))
        self.assertIsNone(parse_version("beta"))

    def test_reconhece_so_o_instalador(self):
        self.assertTrue(ASSET.fullmatch("GuiaDoExilado-Setup-1.2.3.exe"))
        self.assertIsNone(ASSET.fullmatch("GuiaDoExilado-Setup-1.2.3.exe.zip"))


def linha(texto):
    return f"2026/12/09 10:00:00 1 2 [INFO Client 1] {texto}\n"


LOGIN = linha("login: 1.2.3.4")


def entrou(area):
    return linha(f": You have entered {area}.")


def nivel(nome, valor):
    return linha(f": {nome} (Ranger) is now level {valor}")


def eh(nome):
    return linha(f": Character name is {nome} in league Standard")


class LogDoJogo(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / "Client.txt"
        self.arquivo.write_bytes(b"")

    def leitor(self, **opcoes):
        return CampaignLog(self.arquivo, **opcoes)

    def escreve(self, *linhas):
        with self.arquivo.open("ab") as saida:
            saida.write("".join(linhas).encode("utf-8"))

    def visitas(self, eventos):
        return [evento[1:] for evento in eventos if evento[0] == "visit"]

    def test_recompensa_so_conta_na_area_certa(self):
        leitor = self.leitor()
        frio = linha(": Markinho has received +10% to Cold Resistance")
        self.escreve(entrou("Clearfell"), frio)
        self.assertIn(("reward", "Markinho", ("Ato 1", 0)), leitor.poll())
        self.escreve(entrou("Grelwood"), frio)
        self.assertFalse([evento for evento in leitor.poll() if evento[0] == "reward"])

    def test_nivel_do_personagem(self):
        leitor = self.leitor()
        self.escreve(nivel("Markoski", 12), linha(": #Fulano: Markoski (Ranger) is now level 99"))
        self.assertEqual(leitor.poll(), [("level", "Markoski", 12)])

    def test_area_espera_o_personagem_confirmado(self):
        leitor = self.leitor(expected="markoski")
        self.escreve(LOGIN, entrou("Clearfell"))
        self.assertEqual(self.visitas(leitor.poll()), [])
        self.escreve(nivel("Markoski", 5), entrou("Grelwood"))
        self.assertEqual(self.visitas(leitor.poll()), [("Clearfell", "Markoski"), ("Grelwood", "Markoski")])

    def test_cliente_em_portugues(self):
        leitor = self.leitor(expected="Markoski")
        marca = "<<set:F>><<set:S>><<set:FS>>"
        self.escreve(LOGIN, "2026/12/09 10:00:00 1 2 [DEBUG Client 1] [SCENE] Set Source [Margem do Rio]\n",
                     linha(f": {marca}Você entrou em: O Vale Vermelho."),
                     linha(": #Fulano: Markoski (Patrulheira) chegou no nível 99"),
                     linha(": Markoski (Patrulheira) chegou no nível 5"))
        eventos = leitor.poll()
        self.assertEqual(self.visitas(eventos), [("Riverbank", "Markoski"), ("Red Vale", "Markoski")])
        self.assertIn(("level", "Markoski", 5), eventos)
        self.assertNotIn(("level", "Markoski", 99), eventos)
        self.assertEqual(leitor.zone, "Red Vale")

    def test_percebe_o_idioma_do_jogo(self):
        leitor = self.leitor()
        self.escreve(entrou("Clearfell"))
        leitor.poll()
        self.assertFalse(leitor.portuguese)
        self.escreve(linha(": Você entrou em: Margem do Rio."), entrou("Clearfell"))
        leitor.poll()
        self.assertTrue(leitor.portuguese)  # Clearfell tem o mesmo nome nos dois idiomas
        self.escreve(entrou("Riverbank"))
        leitor.poll()
        self.assertFalse(leitor.portuguese)

    def test_proxima_area_da_rota(self):
        zonas = GUIA["acts"][0]["zones"]
        vazio = character_state({}, "x")
        self.assertEqual(next_zone(GUIA, 0, "", vazio), 0)
        self.assertGreater(next_zone(GUIA, 0, "Clearfell", vazio), [z["name"] for z in zonas].index("Clearfell"))
        self.assertIsNone(next_zone(GUIA, 0, zonas[-1]["name"], vazio))
        self.assertEqual(local_names(GUIA)["red vale"], "O Vale Vermelho")

    def test_nome_do_personagem_confirma_as_areas(self):
        leitor = self.leitor(expected="Markoski")
        self.escreve(LOGIN, entrou("Clearfell"), eh("Alt"))
        self.assertEqual(self.visitas(leitor.poll()), [("Clearfell", "Alt")])

    def test_nivel_de_outro_jogador_nao_confirma(self):
        leitor = self.leitor(expected="Markoski")
        self.escreve(LOGIN, entrou("Clearfell"), nivel("Amigo", 30))
        self.assertEqual(self.visitas(leitor.poll()), [])
        self.assertEqual(leitor.character, "")

    def test_login_descarta_as_areas_sem_dono(self):
        leitor = self.leitor(expected="Markoski")
        self.escreve(LOGIN, entrou("Clearfell"), LOGIN, entrou("Grelwood"), nivel("Markoski", 5))
        self.assertEqual(self.visitas(leitor.poll()), [("Grelwood", "Markoski")])
        self.escreve(LOGIN, entrou("Red Vale"))
        self.assertEqual(self.visitas(leitor.poll()), [])

    def test_reabrir_nao_reaplica_o_trecho_lido(self):
        self.escreve(LOGIN, eh("Markoski"), entrou("Clearfell"))
        primeiro = self.leitor()
        self.assertEqual(self.visitas(primeiro.backlog), [("Clearfell", "Markoski")])
        salvo = json.loads(json.dumps(primeiro.processed()))
        self.escreve(entrou("Grelwood"))
        segundo = self.leitor(processed=salvo)
        self.assertEqual(self.visitas(segundo.backlog), [("Grelwood", "Markoski")])
        self.assertEqual((segundo.character, segundo.zone), ("Markoski", "Grelwood"))
        outro = self.leitor(processed={"identity": [0, 0], "offset": salvo["offset"]})
        self.assertEqual(len(self.visitas(outro.backlog)), 2)
        self.assertEqual(len(self.visitas(self.leitor(processed={"offset": "x"}).backlog)), 2)

    def test_codigo_da_area_indica_o_ato(self):
        leitor = self.leitor()
        self.escreve(*(f'2026/12/09 10:00:00 1 2 [DEBUG Client 1] Generating level 9 area "{codigo}" with seed 1\n'
                       for codigo in ("G1_4", "G4_town", "G5_1", "G6_2_1", "G9_1", "MapX")))
        self.assertEqual(leitor.poll(), [("act", "Ato 1"), ("act", "Ato 4"), ("act", "Ato 5"), ("act", "Ato 6")])

    def test_areas_dos_atos_5_e_6_em_ingles_e_portugues(self):
        for ato in GUIA["acts"][4:]:
            for zona in ato["zones"]:
                for nome in (zona["name"], zona["pt"]):
                    with self.subTest(ato=ato["name"], nome=nome):
                        leitor = self.leitor()
                        cena = f"2026/12/09 10:00:00 1 2 [DEBUG Client 1] [SCENE] Set Source [{nome}]\n"
                        gerada = ('2026/12/09 10:00:00 1 2 [DEBUG Client 1] Generating level 60 area '
                                  f'"{"G5" if ato["name"] == "Ato 5" else "G6"}_1" with seed 1\n')
                        self.escreve(LOGIN, eh("Markoski"), gerada, cena)
                        eventos = leitor.poll()
                        self.assertIn(("zone", zona["name"], ato["name"], "Markoski"), eventos)
                        self.assertIn(("visit", zona["name"], "Markoski"), eventos)
                        self.assertIn(("act", ato["name"]), eventos)
                        self.assertEqual(leitor.zone, zona["name"])
                        self.assertEqual(leitor.portuguese, nome == zona["pt"] and nome != zona["name"])


class ProgressoDaCampanha(unittest.TestCase):
    def test_guia_bem_formado(self):
        self.assertEqual(validate_guide(GUIA), [])

    def test_validacao_aponta_erros(self):
        ruim = {"acts": [{"name": "Ato 9", "zones": [], "steps": [
            "Sem separador", "Vale · use para +30 de Espírito.",
            {"text": "Vale · +10% de resistência a fogo.", "reward": {"type": "resist_cold", "value": 10}},
            {"text": "Vale · algo.", "reward": {"type": "inventado"}}]}]}
        self.assertEqual(len(validate_guide(ruim)), 4)

    def test_indices_montados_do_guia(self):
        self.assertEqual((ACT_BY_NAME, REWARD_BY_TEXT), guide_indexes(GUIA))
        self.assertEqual(ACT_BY_NAME[normalized("The Molten Vault")], "Ato 3")
        self.assertEqual(REWARD_BY_TEXT[(normalized("Journey's End"), normalized("2 Passive Skill Points"))],
                         ("Ato 4", 1))
        # As 14 recompensas reconhecidas pelo log; "Kedge Bay / Journey's End" conta nas duas áreas.
        self.assertEqual(len(set(REWARD_BY_TEXT.values())), 14)

    def test_mudancas_so_do_personagem_e_do_guia(self):
        eventos = [("zone", "Clearfell", "Ato 1", "Alt"), ("visit", "Clearfell", "Alt"),
                   ("visit", "Grelwood", "Markoski"), ("level", "Alt", 40), ("level", "Markoski", 7),
                   ("reward", "Markoski", ("Ato 1", 0)), ("reward", "Markoski", ("Ato 1", 99)),
                   ("reward", "Markoski", ("Ato 77", 0)), ("act", "Ato 77")]
        ato = GUIA["acts"][0]
        self.assertEqual(log_changes(GUIA, "markoski", eventos),
                         ({step_key(GUIA["version"], ato, 0)}, {zone_key(GUIA["version"], ato, "Grelwood")}, 7, 0))

    def test_area_visitada_marca_a_etapa(self):
        chave = visited_zone_key(GUIA, "Clearfell")
        self.assertEqual(chave, zone_key(GUIA["version"], GUIA["acts"][0], "Clearfell"))
        self.assertIsNone(visited_zone_key(GUIA, "Hideout Qualquer"))
        progresso = update_state({}, "markoski", areas_add=[chave])
        estado = character_state(progresso, "markoski")
        faltando = [area["name"] for area in act_status(GUIA, 0, estado)["missing_zones"]]
        self.assertNotIn("Clearfell", faltando)
        self.assertIn("Grelwood", faltando)
        desmarcado = update_state(progresso, "markoski", toggle_area=chave)
        self.assertEqual(character_state(desmarcado, "markoski")["areas"], [])

    def test_progresso_antigo_continua_valendo(self):
        antiga = step_key(GUIA["version"], GUIA["acts"][0], 0)
        progresso = load_progress(json.dumps({"markoski": [antiga]}))
        estado = character_state(progresso, "markoski")
        self.assertEqual((estado["rewards"], estado["areas"], estado["level"]), ([antiga], [], None))
        salvo = json.loads(dump_progress(update_state(progresso, "markoski", level=12)))
        # A versão 1.0.3 lê set(progresso[personagem]) e mantém as outras chaves ao salvar.
        self.assertEqual(salvo["markoski"], [antiga])
        self.assertEqual(salvo[CAMPAIGN_KEY], {"markoski": {"areas": [], "level": 12}})
        self.assertEqual(character_state(salvo, "markoski")["level"], 12)

    def test_guia_da_versao_1_0(self):
        self.assertEqual([ato["name"] for ato in GUIA["acts"]], [f"Ato {n}" for n in range(1, 7)])
        # Mudar "version" zera as marcações salvas (a 1.0 pede personagem novo); o rodapé usa "label".
        self.assertEqual(GUIA["version"], "1.0 · Atos 1–6")
        self.assertIn("1.0", GUIA["label"])
        self.assertNotIn("Siege of Oriath", json.dumps(GUIA["acts"][3], ensure_ascii=False))

    def test_atos_5_e_6_sem_texto_de_log(self):
        # Áreas e recompensas dos Atos 5 e 6 vêm de guias: nada é marcado sozinho pelo log.
        for ato in GUIA["acts"][4:]:
            for step in ato["steps"]:
                self.assertNotIn("log", step)
                self.assertIn("a confirmar", step_text(step))
        self.assertEqual(ACT_BY_NAME[normalized("Oriath Harbour")], "Ato 5")
        self.assertEqual(ACT_BY_NAME[normalized("The Cisterns")], "Ato 5")
        self.assertEqual(ACT_BY_NAME[normalized("Nexus of Nightmare")], "Ato 6")
        self.assertEqual(ZONE_ALIASES[normalized("Sonho de Oriana")], "Oriana's Dream")
        self.assertEqual([len(ato["zones"]) for ato in GUIA["acts"][4:]], [17, 7])
        self.assertEqual(step_reward(GUIA["acts"][4]["steps"][2]), {"type": "spirit", "value": 40})

    def test_area_do_ato_5_indica_o_ato_atual(self):
        area = visited_zone_key(GUIA, "Oriath Harbour")
        estado = character_state(update_state({}, "x", areas_add=[area]), "x")
        atual, relatorio = missing_report(GUIA, estado)
        self.assertEqual(atual, 4)
        self.assertTrue(relatorio[3]["behind"])
        self.assertFalse(relatorio[5]["behind"])

    def test_nomes_de_area_unicos_entre_os_atos(self):
        ingles, portugues = {}, {}
        for ato in GUIA["acts"]:
            for zona in ato["zones"]:
                chave = normalized(zona["name"])
                self.assertNotIn(chave, ingles, f'{zona["name"]} repetida ({ato["name"]})')
                ingles[chave] = ato["name"]
                if zona.get("pt"):
                    pt = normalized(zona["pt"])
                    self.assertNotIn(pt, portugues, f'{zona["pt"]} repetida ({ato["name"]})')
                    portugues[pt] = ato["name"]
        # Um nome em português que coincide com um nome em inglês de outra área trocaria a área no log.
        for pt in portugues:
            if pt in ingles:
                self.assertEqual(normalized(ZONE_ALIASES[pt]), pt)

    def test_atos_5_e_6_vem_logo_depois_do_ato_4(self):
        nomes = [ato["name"] for ato in GUIA["acts"]]
        self.assertEqual(nomes[3:6], ["Ato 4", "Ato 5", "Ato 6"])
        self.assertEqual(len(set(nomes)), len(nomes))


    def test_marcacoes_do_guia_antigo_nao_contam(self):
        antiga = "0.5.5h · Atos 1–4 e Interlúdios|Ato 1|1"
        estado = character_state(load_progress(json.dumps({"x": [antiga]})), "x")
        atual, relatorio = missing_report(GUIA, estado)
        self.assertEqual(sum(ato["done"] for ato in relatorio), 0)
        salvo = character_state(update_state(load_progress(json.dumps({"x": [antiga]})), "x", level=2), "x")
        self.assertEqual(salvo["rewards"], [antiga])

    def test_progresso_dos_interludios_e_ignorado_sem_ser_apagado(self):
        versao = GUIA["version"]
        valida = step_key(versao, GUIA["acts"][0], 0)
        antigas = [f"{versao}|{nome}|1" for nome in ("Holten", "Barya", "Doryani")]
        area = f"{versao}|Holten|area:refuge"
        progresso = load_progress(json.dumps({"x": [valida, *antigas],
                                              CAMPAIGN_KEY: {"x": {"areas": [area], "level": 40}}}))
        estado = character_state(progresso, "x")
        atual, relatorio = missing_report(GUIA, estado)
        self.assertEqual((atual, sum(ato["done"] for ato in relatorio)), (0, 1))
        self.assertNotIn("+40", missing_summary(GUIA, estado))
        # Eventos antigos do log (área ou recompensa de interlúdio) não geram marcação.
        eventos = [("zone", "Refuge", None, "x"), ("visit", "Refuge", "x"), ("reward", "x", ("Doryani", 0))]
        self.assertEqual(log_changes(GUIA, "x", eventos), (set(), set(), None, None))
        self.assertIsNone(compact_info(GUIA, "Refuge", estado)[2])
        salvo = character_state(update_state(progresso, "x", level=41), "x")
        self.assertEqual((set(salvo["rewards"]), salvo["areas"]), ({valida, *antigas}, [area]))

    def test_progresso_corrompido_nao_e_sobrescrito(self):
        with self.assertRaises(ValueError):
            load_progress("{quebrado")
        self.assertEqual(load_progress(""), {})
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "Progresso_atos.json"
            arquivo.write_text("{quebrado", encoding="utf-8")
            copia = quarantine(arquivo)
            self.assertFalse(arquivo.exists())
            self.assertRegex(copia.name, r"^Progresso_atos\.corrompido-\d{8}-\d{6}\.json$")
            self.assertEqual(copia.read_text(encoding="utf-8"), "{quebrado")

    def test_tipos_de_recompensa(self):
        frio = {"type": "resist_cold", "value": 10}
        self.assertEqual(step_reward(GUIA["acts"][0]["steps"][0]), frio)
        self.assertEqual(step_reward("Clearfell · Beira: use a cabeça para +10% de resistência a gelo."), frio)
        self.assertEqual(step_reward("Khari Crossing · use o Molten Shrine para +5% de vida máxima."),
                         {"type": "life_pct", "value": 5})
        self.assertIsNone(reward_kind("Ogham Village · Finding the Forge, se precisar."))
        self.assertIsNone(reward_kind({"text": "Qimah · escolha.", "reward": {"type": "choice", "value": 0}}))
        self.assertEqual(step_text({"text": "A · b"}), step_text("A · b"))

    def test_resumo_do_que_falta(self):
        texto = missing_summary(GUIA, character_state({}, "x"))
        self.assertIn("+10% res. fogo", texto)
        self.assertIn("+20% res. raio", texto)
        self.assertIn("+100 de espírito", texto)
        coletou = update_state({}, "x", rewards_add=[step_key(GUIA["version"], GUIA["acts"][2], 3)])
        self.assertNotIn("fogo", missing_summary(GUIA, character_state(coletou, "x")))

    def test_recompensas_da_1_0_e_areas_opcionais(self):
        esperado = {("Ato 5", "The Cisterns"): ("life_pct", 5), ("Ato 5", "The Grand Arena"): ("passive", 2),
                    ("Ato 5", "Blighted Crypt"): ("spirit", 40), ("Ato 5", "Den of Pleasure"): ("passive", 2),
                    ("Ato 6", "Oriana's Dream"): ("passive", 2), ("Ato 6", "Nexus of Nightmare"): ("passive", 2)}
        achadas = {}
        for ato in GUIA["acts"][4:]:
            for step in ato["steps"]:
                reward = step_reward(step)
                achadas[(ato["name"], step_parts(step)[0])] = (reward["type"], reward["value"])
        self.assertEqual(achadas, esperado)
        texto = missing_summary(GUIA, character_state({}, "x"))
        self.assertIn("+5% de vida", texto)
        self.assertIn("+100 de espírito", texto)
        # Passivas: 2 dos Atos 1-4 (se houver) + 8 novos; confere só o acréscimo dos Atos 5 e 6.
        def passivas(guia):
            return sum(step_reward(s)["value"] for a in guia["acts"] for s in a["steps"]
                       if step_reward(s) and step_reward(s)["type"] == "passive")
        antigo = {"version": GUIA["version"], "acts": GUIA["acts"][:4]}
        self.assertEqual(passivas(GUIA) - passivas(antigo), 8)
        # Coletar a recompensa da Blighted Crypt tira só 40 de espírito do resumo.
        coletou = update_state({}, "x", rewards_add=[step_key(GUIA["version"], GUIA["acts"][4], 2)])
        antes = missing_summary(GUIA, character_state({}, "x"))
        depois = missing_summary(GUIA, character_state(coletou, "x"))
        self.assertIn("+60 de espírito", depois)
        self.assertNotEqual(antes, depois)

    def test_areas_opcionais_nao_contam_na_barra(self):
        ato = GUIA["acts"][4]
        opcionais = [z["name"] for z in ato["zones"] if z.get("optional")]
        self.assertEqual(opcionais, ["Blighted Crypt", "Den of Pleasure"])
        obrigatorias = [z for z in ato["zones"] if not z.get("optional")]
        vazio = act_status(GUIA, 4, character_state({}, "x"))
        self.assertEqual(vazio["total"], len(obrigatorias) + len(ato["steps"]))
        chaves = [zone_key(GUIA["version"], ato, z) for z in opcionais]
        estado = character_state(update_state({}, "x", areas_add=chaves), "x")
        status = act_status(GUIA, 4, estado)
        self.assertEqual(status["done"], 0)
        self.assertTrue(status["visited_any"])
        todas = [zone_key(GUIA["version"], ato, z["name"]) for z in obrigatorias]
        estado = character_state(update_state({}, "x", areas_add=todas), "x")
        self.assertEqual(act_status(GUIA, 4, estado)["done"], len(obrigatorias))

    def test_recompensa_de_ato_anterior_fica_para_tras(self):
        area = visited_zone_key(GUIA, "Sandswept Marsh")
        estado = character_state(update_state({}, "x", areas_add=[area]), "x")
        atual, relatorio = missing_report(GUIA, estado)
        self.assertEqual(atual, 2)
        self.assertTrue(relatorio[0]["behind"])
        self.assertFalse(relatorio[2]["behind"])

    def test_modo_compacto(self):
        estado = character_state({}, "x")
        objetivo, proxima, faltam = compact_info(GUIA, "Clearfell", estado)
        self.assertIn("resistência a gelo", objetivo)
        self.assertEqual(proxima, "Grelwood")
        self.assertEqual(faltam, len(GUIA["acts"][0]["steps"]))
        self.assertIsNone(compact_info(GUIA, "", estado)[2])

    def test_modo_compacto_sem_zones(self):
        guia = {"version": "x", "acts": [{"name": "Ato 5", "steps": ["Vila Nova · fale com o ferreiro."]}]}
        self.assertEqual(compact_info(guia, "Vila Nova", character_state({}, "x")), ("fale com o ferreiro.", "", 1))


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


# Cabeçalhos iguais aos de uma cópia real do cliente em português; afixos conforme o poe2db.tw/pt.
BOTAS_PT = """Classe do Item: Botas
Raridade: Raro
Trilha Funesta
Botas de Couro Cru
--------
Nível do Item: 81
--------
{ Modificador de Prefixo "Robusto"(Nível: 5) — Vida }
+45(40-49) de vida máxima
{ Modificador de Prefixo "do Corredor"(Nível: 3) — Velocidade }
Velocidade de movimento aumentada em 20%
{ Modificador de Sufixo "da Brasa"(Nível: 4) — Elemental, Fogo, Resistência }
+28(26-30)% à resistência a dano de fogo
"""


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
        self.assertEqual(line_stats("+30(20-30)% à resistência a dano de fogo"), {"fire": 30})
        self.assertEqual(line_stats("+12% à resistência a dano elétrico"), {"lightning": 12})
        self.assertEqual(line_stats("+9% a todas as resistências elementais"), {"fire": 9, "cold": 9, "lightning": 9})
        self.assertEqual(line_stats("+20 de mana máximo"), {"mana": 20})
        self.assertEqual(line_stats("+8 à Força"), {"str": 8})

    def test_item_em_portugues_contra_build_em_ingles(self):
        relatorio = upgrade_report(BOTAS_PT, PECA)
        self.assertTrue(relatorio["slot_ok"] and relatorio["portuguese"])
        self.assertEqual(relatorio["missing"], ["+40% to Cold Resistance"])
        self.assertIn("Vida −35", relatorio["losses"])
        _, raridade, _, afixos = read_item(BOTAS_PT)
        self.assertEqual((raridade, len(afixos)), ("raro", 3))
        achados = dict(compare_affixes(afixos, PECA["affixes"]))
        self.assertEqual(roll_gap(achados["+80 to maximum Life"], "+80 to maximum Life"), (45.0, 80.0, ""))
        self.assertIsNone(achados["+40% to Cold Resistance"])
        vida = [texto for _, texto in afixos if "vida" in texto][0]
        self.assertTrue(matches(vida, ["to maximum life"]) and matches(vida, ["vida maxima"]))
        self.assertFalse(matches(vida, ["to maximum mana"]))

    def test_armadura_nao_reconhece_linha_base(self):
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


class LogAutomatico(unittest.TestCase):
    def test_acha_cliente_avulso_poe2_production(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest import mock
        import LogCampanha
        with tempfile.TemporaryDirectory() as raiz:
            log = Path(raiz) / "Grinding Gear Games" / "Path of Exile 2 - poe2_production" / "logs" / "Client.txt"
            log.parent.mkdir(parents=True)
            log.write_text("", encoding="utf-8")
            with mock.patch.dict(os.environ, {"ProgramFiles": raiz, "ProgramFiles(x86)": raiz}), \
                    mock.patch.object(LogCampanha, "running_game_folder", return_value=None):
                self.assertEqual(LogCampanha.automatic_log(), log)

    def test_prefere_pasta_do_jogo_aberto(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        import LogCampanha
        with tempfile.TemporaryDirectory() as raiz:
            log = Path(raiz) / "Jogos" / "PoE2" / "logs" / "Client.txt"
            log.parent.mkdir(parents=True)
            log.write_text("", encoding="utf-8")
            with mock.patch.object(LogCampanha, "running_game_folder", return_value=log.parent.parent):
                self.assertEqual(LogCampanha.automatic_log(), log)


class TradeDaPecaDaBuild(unittest.TestCase):
    def test_raro_leva_afixos_como_filtro(self):
        import json
        from urllib.parse import parse_qs, urlsplit
        from Mercado import piece_trade_link
        peca = {"rarity": "rare", "name": "Chimeric Ward", "base": "Sleek Jacket"}
        link = piece_trade_link(peca, "Standard", ["+31 to Dexterity", "+38% to Cold Resistance"])
        query = json.loads(parse_qs(urlsplit(link).query)["q"][0])["query"]
        self.assertEqual(query["type"], "Sleek Jacket")
        minimos = {f["id"]: f["value"]["min"] for f in query["stats"][0]["filters"]}
        self.assertEqual(minimos, {"explicit.stat_3261801346": 26, "explicit.stat_4220027924": 32})

    def test_unico_continua_por_nome(self):
        from Mercado import piece_trade_link
        link = piece_trade_link({"rarity": "unique", "name": "Tabula", "base": "Garb"}, "Standard",
                                ["+10 to Dexterity"])
        self.assertIn("Tabula", link)
        self.assertNotIn("stat_", link)

    def test_abre_o_site_de_trade_do_poe2(self):
        from Mercado import trade_link
        origem = "https://pathofexile2.com/trade/search/poe2"
        item = ("", "rare", False, ())
        self.assertEqual(trade_link("", item, ""), origem)
        self.assertEqual(trade_link("", item, "Runes of Aldur"), origem + "/Runes%20of%20Aldur")
        link = trade_link("Rarity: Rare\nChimeric Ward\nSleek Jacket", item, "Standard")
        self.assertTrue(link.startswith(origem + "/Standard?q="), link)


class TradeDoItemCopiado(unittest.TestCase):
    """O mesmo caminho do botão "Pesquisar com N filtro(s) no Trade"."""

    CAMINHO = "/trade/search/poe2/"

    def link(self, liga, raw=BOTAS, **opcoes):
        from Mercado import supported_filters, trade_bounds, trade_link
        item = read_item(raw)
        # mínimo sugerido pela tela: 90% do roll
        filtros = [(chave, trade_bounds(f"{valor * .9:g}", "")) for chave, _, valor in supported_filters(item)]
        return trade_link(raw, item, liga, filtros, **opcoes)

    def abrir(self, link):
        import json
        from urllib.parse import parse_qs, unquote, urlsplit
        partes = urlsplit(link)
        self.assertEqual((partes.scheme, partes.netloc), ("https", "pathofexile2.com"))
        self.assertTrue(partes.path.startswith(self.CAMINHO), link)
        return unquote(partes.path[len(self.CAMINHO):]), json.loads(parse_qs(partes.query)["q"][0])

    def test_raro_com_filtros(self):
        liga, dados = self.abrir(self.link("Conquerors of Wraeclast"))
        self.assertEqual(liga, "Conquerors of Wraeclast")
        self.assertEqual(dados["sort"], {"price": "asc"})
        consulta = dados["query"]
        self.assertEqual(consulta["status"], {"option": "online"})
        self.assertEqual(consulta["type"], "Rawhide Boots")
        self.assertNotIn("name", consulta)  # nome de raro é sorteado: não filtra
        self.assertEqual(consulta["stats"][0]["type"], "and")
        minimos = {f["id"]: f["value"] for f in consulta["stats"][0]["filters"]}
        self.assertEqual(minimos, {"explicit.stat_2250533757": {"min": 22.5},
                                   "explicit.stat_3299347043": {"min": 40.5},
                                   "explicit.stat_1050105434": {"min": 40.5},
                                   "explicit.stat_3372524247": {"min": 25.2}})

    def test_raro_sem_prender_a_base(self):
        _, dados = self.abrir(self.link("Conquerors of Wraeclast", same_base=False))
        self.assertNotIn("type", dados["query"])
        self.assertEqual(len(dados["query"]["stats"][0]["filters"]), 4)

    def test_liga_com_espacos_vai_codificada(self):
        link = self.link("HC Conquerors of Wraeclast")
        self.assertIn("/poe2/HC%20Conquerors%20of%20Wraeclast?q=", link)
        self.assertNotIn(" ", link)
        self.assertEqual(self.abrir(link)[0], "HC Conquerors of Wraeclast")

    def test_sem_liga_abre_so_a_pagina_inicial_mesmo_com_filtros(self):
        self.assertEqual(self.link(""), "https://pathofexile2.com/trade/search/poe2")

    def test_unico_vai_por_nome_e_base(self):
        unico = "Item Class: Boots\nRarity: Unique\nWanderlust\nWrapped Sandals\n--------\nItem Level: 12\n"
        _, dados = self.abrir(self.link("Conquerors of Wraeclast", raw=unico))
        self.assertEqual((dados["query"]["name"], dados["query"]["type"]), ("Wanderlust", "Wrapped Sandals"))
        self.assertNotIn("stats", dados["query"])


class OssosAbissaisPorClasse(unittest.TestCase):
    def test_nomes_de_classe_novos_e_antigos(self):
        from Itens import abyss_advice
        ossos = {
            "Preserved Jawbone": ("One Hand Maces", "Two Hand Maces", "One Hand Swords", "Two Hand Swords",
                                  "One Handed Maces", "Two Handed Swords"),
            "Preserved Rib": ("Tower Shields", "Crest Shields", "Targes", "Shields"),
        }
        for osso, classes in ossos.items():
            for classe in classes:
                with self.subTest(classe=classe):
                    item = (classe, "rare", False, [("Prefixo", "+50 to maximum Life")])
                    conselho = abyss_advice(item, [], "Sufixo", "Chaos Resistance")
                    self.assertIn(f"use {osso}.", conselho)


class InstaladorDaAtualizacao(unittest.TestCase):
    def test_caminho_com_espacos_vai_inteiro(self):
        from Atualizacao import installer_command
        comando = installer_command(r"F:\TEMP\Guia do Exilado\GuiaDoExilado-Setup-1.0.8.exe")
        self.assertEqual(comando[0], r"F:\TEMP\Guia do Exilado\GuiaDoExilado-Setup-1.0.8.exe")
        self.assertIn("/ATUALIZAR=1", comando)


if __name__ == "__main__":
    unittest.main(verbosity=2)
