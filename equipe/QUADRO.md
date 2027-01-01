# Quadro da equipe — Guia do Exilado

Leia antes de começar. Ao terminar, escreva na sua seção (data, o que fez, o que falta).
Mantenha curto: resumos, não logs. Itens resolvidos vão para "Histórico" com uma linha.

## Em andamento
- 2026-12-11 · PR #9 `equipe/sem-interludios` (1.0.12): tira os Interlúdios do guia; revisado, 81 testes ok, aguarda o Markoski. Renumerar 1.0.9–1.0.11 se ele entrar primeiro.
- 2026-12-12 · `equipe/atualizacao-1.0` · 1.1.0 para o PoE2 1.0, Atos 5 e 6: aprimora → programa → revisa (sem bloqueios) → testa (90 testes ok) → design (textos). PR #10 aberto, aguarda o Markoski. Base: `equipe/sem-interludios` (PR #9): juntar o #9 antes. Falta validar no jogo (roteiro na seção testa).

## Decisões em aberto (o Markoski decide)
- poe.ninja (https://poe.ninja/docs/api): a documentação pede intermediário próprio para programas de desktop e veda endpoints fora da economia a terceiros. Hoje o `Mercado.py` consulta direto e o `ImportarBuild.py` baixa de `poe.ninja/poe2/pob/raw/`. Manter, mudar ou perguntar a eles?
- Migrar a interface de Tkinter para Qt (PySide6)? Ganha transparência real e visual moderno; custa reescrever as telas.

## Pendências por agente
### programa
- Atualização para o PoE2 1.0 (Atos 5 e 6) — tarefa agendada para 12/12 prepara rascunho em PR.
- 2026-12-09 · Lote "builds" na branch `equipe/builds` (aguarda revisa):
  - Importar por link (pobb.in, poe.ninja/poe2/pob, pastebin, maxroll, pob.codes, poe2db) → `build_link`/`download_build`
    em `ImportarBuild.py`, baixado no worker, com User-Agent, timeout, MAX_BYTES e pausa por Retry-After em 429.
    Link de personagem do poe.ninja recusado com orientação ("Copy PoB code").
  - `parse_pob` grava `summary` (<Build> + <PlayerStat>) e `stage` (title do ItemSet). Perfis antigos abrem sem resumo.
  - Novos módulos: `Perfis.py` (renomear/apagar/importar sem sobrescrever, cartões, total de preço),
    `Comparar.py` ("Isso é upgrade?": ganha/perde e afixos que faltam), `PainelBuild.py` (novo "Guia da build").
  - `Mercado.py`: `Market.unique_prices` e `piece_trade_link`. Botão "Gerenciar" ao lado do seletor de build.
  - 2026-12-09 · Correções da revisão concluídas: pausa por 429 e cache de falha no mercado, faixas/variantes do PoB2
    no "Isso é upgrade?", slot diferente, resumo só no conjunto ativo, links e redirecionamentos mais restritos.
  - Pendente: validar no Windows (layout do painel, rolagem, downloads reais dos 6 sites, preços na liga atual).
- 2026-12-09 · Branch `equipe/atos`: progresso da campanha. `zones` no Atos.json (Atos 1–4 e interlúdios,
  formato no CLAUDE.md), áreas visitadas e nível por personagem (`app/Progresso.py`), evento de nível no log
  (só inglês), tela "O que falta" (barra por ato, recompensas atrasadas em destaque, resumo dos bônus
  permanentes) e modo compacto com objetivo + próxima área. 31 testes ok. Falta: validar no Windows/jogo;
  texto em português do aviso de nível; marcar `optional` foi decisão minha (Mud Burrow, Freythorn,
  Venom Crypts, Azak Bog, Wolvenhold) — conferir. Para a 1.0: preencher `zones` dos Atos 5 e 6.
- 2026-12-09 · `equipe/atos`, correções da revisão: áreas só com personagem confirmado, progresso compatível com a
  1.0.3, steps com `reward`/`log`, índices do Atos.json. Falta validar no Client.txt real (login, "(null)", G5/G6).
- 2026-12-09 · As duas frentes unidas e publicadas como **1.0.4** (o Markoski aprovou). A 1.1.0 fica para a tarefa
  de sábado (Atos 5 e 6), que agora parte da `main`. `app/teste_telas.py` abre as telas no Windows do GitHub e gera prints.
- 2026-12-09 · Branch `equipe/ptbr` (1.0.5, aprovada pelo Markoski): cliente em português. Campo `pt` nas áreas do Atos.json, aviso de nível e "Você
  entrou em:", e `app/Idioma.py` (afixo PT → inglês). Fontes: poe2db.tw/pt, uma cópia real de item e linhas de log do PoE 1.
  Falta: confirmar no Client.txt do PoE 2 em português; texto de "recebeu" (recompensa) e "Character name is";
  preço de único/moeda e Trade (poe.ninja só tem nomes em inglês).
- 2026-12-09 · Branch `equipe/visual` (1.0.6, aprovada pelo Markoski), a partir dos prints e da avaliação do design e do
  jogador: botões escondidos na campanha, telas baixas, cores das barras, compacto opaco com posição salva, nomes PT na
  tela, rota na área atual, "Importar build" em Habilidades. `teste_telas.py` acusa botão ou texto cortado.
  Fica para depois: resumo de "O que falta" em lista, plural "(s)" e mensagem de erro no Preço.
- 2026-12-12 · Branch `equipe/atualizacao-1.0` (**1.1.0**, a partir da 1.0.12 do PR #9). Atos.json: `version` "1.0 · Atos 1–6"
  (zera as marcações do guia 0.5.5h; ficam no arquivo, ignoradas), Atos 5 (17 áreas) e 6 (7 áreas) com `pt` do poe2db,
  6 steps com `reward` e "(segundo guias, a confirmar)", nenhum `log`. Decisões: Blighted Crypt e Den of Pleasure
  `optional: true` (como Freythorn/Azak Bog: a recompensa continua como step e conta em "O que falta");
  +5% caos do High Templar e +1 ponto da pescaria só citados na `tip` do Ato 5 (step em texto com "+5% de resistência"
  exigiria `reward`); Ato 4: removido o step "Kingsmarch · Siege of Oriath" (missão do Interlúdio desativada; fecha
  4 pontos por ato, 24 no guia + 1 da pescaria = 25 dos guias); Journey's End mantido "a confirmar".
  `LogCampanha.py` sem mudança (áreas novas vêm do Atos.json; G5/G6 seguem suposição). Craft: regra nova do Fracturing
  (abissais/Desecrated não contam nem fraturam) em `PlanejarCraft.py`; não há limite fixo de qualidade 40 no código.
  Build de exemplo renomeada para "(0.5.5, histórico)". 85 testes ok.
  Pendente: confirmar no Client.txt da 1.0 os códigos G5/G6, nomes das áreas, textos "has received" (para preencher `log`)
  e as recompensas; escudos (Tower/Crest/Targe) e omens/essências não mexidos ("AFIXOS ABISSAIS" do Como_usar segue 0.5.5);
  o parágrafo "Atos 5 e 6" do CLAUDE.md ficou desatualizado (não editei o CLAUDE.md).
### revisa
- 2026-12-12 · Revisão de `equipe/atualizacao-1.0` (1.1.0): sem bloqueios; 85 testes ok. Chaves antigas (`0.5.5h…|`) não colidem com `1.0 · Atos 1–6|`; nenhum `log` novo; política da GGG sem impacto. Sugestões: atualizar o parágrafo "Atos 5 e 6" do CLAUDE.md; trocar texto "AFIXOS ABISSAIS" do Como_usar; conferir G5/G6 no Client.txt.
- Revisar o fluxo de atualização automática (`app/Atualizacao.py`) com olhar de segurança.
- 2026-12-14 · `equipe/trade-1.0` (1.1.1, PR #11): bloqueio único é testar o link novo do Trade no navegador (único, raro com filtros, liga com espaço) antes de juntar.
### testa
- 2026-12-14 · `equipe/trade-1.0`: 97 testes ok. Falta o Markoski validar Trade e `Item Class` de maça, espada e escudo (passos no PR #11). Visto: cliente em português envia o nome da base em português ao Trade em inglês; reproduzido no código, confirmar no site.
- 2026-12-12 · `equipe/atualizacao-1.0`: +5 testes em `app/testes.py` (90 no total, todos passam): 24 áreas dos Atos 5/6 por nome
  inglês e `pt` (SCENE + `Generating level` G5/G6 → zone/visit/act no ato certo); recompensas novas em `step_reward`
  e no resumo (+100 espírito, passivas +8); opcionais (Blighted Crypt, Den of Pleasure) fora da barra; nomes únicos en/pt;
  Atos 5 e 6 logo após o Ato 4. Sem bug achado. Sem cobertura: prefixo G5/G6 real, textos `has received` (sem `log`), tela.
- Montar o teste automático no GitHub Actions: instalar, abrir, janela falsa "Path of Exile 2",
  copiar itens de exemplo, print de cada tela, conferir o log.
- Quando houver acesso ao PC do Markoski: validar overlay por cima do jogo, Client.txt real e atualização pelo botão.
### aprimora
- Comparar com Exiled Exchange 2, Exile-UI e Craft of Exile 2 e listar o que falta, em ordem de valor.
- 2026-12-09 · Pesquisa para o lote "builds" (fonte: código do PathOfBuilding-PoE2, MIT, commit 0ed218c):
  - Links → URL do código (tabela `buildSites.websiteList` em `src/Modules/BuildSiteTools.lua`):
    pobb.in/<id> → `https://pobb.in/pob/<id>`; poe.ninja/poe2/pob/<id> → `https://poe.ninja/poe2/pob/raw/<id>`;
    pastebin.com/<id> → `https://pastebin.com/raw/<id>`; maxroll.gg/poe2/pob/<id> → `https://maxroll.gg/poe2/api/pob/<id>`;
    pob.codes/b/<id> → `https://api.pob.codes/<id>/raw`; poe2db.tw/pob/<id> → `https://poe2db.tw/pob/<id>/raw`.
    A resposta é o próprio código (base64+zlib), que já passa no `decode_pob`. O PoB manda User-Agent
    `Path of Building/<versão>`; usar o nosso (`GuiaDoExilado/<VERSION>`) e tratar 429/Retry-After.
  - Página de personagem do poe.ninja (builds): só há o botão "Copy PoB code"; sem API pública documentada → não automatizar.
  - XML: `<Build level className ascendClassName mainSocketGroup targetVersion>` com filhos
    `<PlayerStat stat="" value=""/>` (Life, EnergyShield, Mana, Spirit, FireResist, ColdResist, LightningResist,
    ChaosResist, Armour, Evasion, TotalEHP, CombinedDPS, TotalDPS, FullDPS...), `<MinionStat>`, `<FullDPSSkill>`.
    ItemSet/SkillSet/Spec NÃO têm atributo de nível: progressão só pelo `title` (ex.: "Lv 1-30").
  - "É upgrade?": PoB2 mostra "Equipping this item in <slot> will give you:" + diferença de stats (verde/vermelho);
    Exile-UI (modo league-start) compara com o item equipado: DPS/vel. ataque em armas, vida/resistências em defesa
    e lista os stats desejados que se perdem; Exiled Exchange 2 não compara com equipamento (só preço/filtros).
  - Proposta leve: comparar o item copiado com a peça do mesmo slot no conjunto ativo da build (afixos
    por assinatura, vida/ES/res. somadas) e mostrar "+ ganha / − perde"; sem cálculo de DPS.
- 2026-12-12 · Pesquisa PoE2 1.0 em `equipe/pesquisa-1.0.md`. Atos 5 (17 áreas, nível 54–60) e 6 (7 áreas, 61–64): nomes e níveis
  confirmados no poe2db + 3 guias; nomes PT do poe2db. NÃO há código G5_x/G6_x por área em nenhuma fonte (só G5_WorldMap) e nenhum
  texto "has received" do Ato 5/6. Recompensas do Ato 5/6 só em guias (+40 Spirit no Blighted Crypt, +5% vida Cisterns, +2 pontos
  em Grand Arena/Den of Pleasure/Oriana/Nexus); o destino exato dos Interlúdios é inferência. Notas oficiais e exilesbase bloqueados.
### jogador
- 2026-12-09 · Primeira avaliação da 1.0.3 (pelo código, sem uso real). Top 3:
  1. Painel 720x700 fixo em +24+90, sempre por cima: cobre o baú no esconderijo, não lembra posição,
     sem atalho para esconder; no Modo compacto o painel grande continua aberto; o compacto (canto sup.
     direito) cobre o minimapa. → programa/design
  2. Primeira vez: "Importar build" escondido em "Configurar metas"; ~10 ações até ter um alvo;
     Como_usar.txt longo, com nome antigo e botões que não existem (Reavaliar, Ver guia, Liga do mercado).
  3. Preço: depende da tela aberta (copiar na tela Craft bagunça a sessão de craft); raro não recebe
     número (só Trade no navegador ou chave StashSage); cliente PT-BR provavelmente não casa nomes com
     poe.ninja/Trade (a confirmar com cópia PT-BR).
- Também: no item mágico, cada Augment troca o nome e zera contador e "Entrou/Saiu"; limite padrão de 6
  tentativas substitui a sugestão; guia de atos/planejador ainda 0.5.5h.
- Pendente: repetir com prints/uso real no PC do Markoski (monitor 1366x768 e 4K a 150%, cliente PT-BR).
### design
- Validar nos prints: barra de título escura (Win 11), ilustrações largas, modo compacto transparente.
- 2026-12-12 · Revisão de textos da 1.1.0: marcador "(segundo guias, a confirmar)" virou "· a confirmar" no fim dos steps (Atos.json, 7 steps); título "AFIXOS ABISSAIS" do Como_usar.txt passou a "(texto da 0.5.5, a confirmar na 1.0)". Rótulo "PoE2 1.0 · Atos 1–6" ok. Testes: 90 OK. Pendente: conferir em tela o tamanho da linha dos steps a 150%.

## Teste real no PC do Markoski (2026-12-09)
- 1.0.6 instalada em F:\Markoski\Guia do Exilado (C: está cheio: download falhou e %APPDATA% pode não gravar — avaliar guardar dados ao lado do .exe quando o C: não tiver espaço).
- Overlay fica por cima do PoE2 com o jogo em foco. OK.
- Compacto abre no canto superior direito e cobre o topo do inventário → precisa arrastar/lembrar posição.
- Client.txt real (cliente em inglês): área entra por `[SCENE] Set Source [Nome]` (ex.: "Stones of Serle", "Qimah Reservoir") e `Generating level N area "P2_7"` / `"P1_2"`. Não há linha "You have entered". Áreas do prelúdio usam código P1_x/P2_x (a regex AREA só aceita G\d+) e não estão no Atos.json → compacto mostra "Aguardando área". Incluir prelúdio/novos códigos na atualização 1.0.
- Ctrl+Alt+C simulado pelo Claude foi lido pelo jogo como habilidade; teste do atalho fica com o Markoski no teclado real.
- "Guia da build" sem build abre messagebox com "slot" em inglês → trocar por cartão explicando como importar.

## Novidades do jogo
Últimos 30 dias. Notas oficiais da 1.0.0 não puderam ser abertas na vigilância de 11/12: o conteúdo delas vem de terceiros.
- 2027-01-01 · 1.0.1 Hotfix 9 (31/12): Execratus Poleaxe com unit revive 100%→80%, Bloodbound Archers sem Siphoning Shot em todos os alinhados, impale de minion corrigido, crash de instância · Só informativo · https://poe2k.com/db/patch-notes/hotfixes
- 2027-01-01 · 1.0.1 Hotfix 8 (30/12): nível de Sevira sobe certo após a primeira morte, dano ajustado em Oriana e Eldra, busca no Augment Stash Tab corrigida, skills inacessíveis com weapon sets desativados; nenhuma mudança de área ou recompensa da campanha · Só informativo · https://www.gamerfuzion.com/path-of-exile-2-1-0-1-hotfix-8-7-6-patch-notes-sevira-level-fix-oriana-eldra-damage-disappearing-skills/
- 2027-01-01 · 1.0.1 Hotfixes 5–7 (25–29/12): crash no login com Zalatl's Ire corrompido, reroll de Ritual no co-op, efeito do Notable do Ancients Temple desativado · Só informativo · mesma fonte do Hotfix 9
- 2027-01-01 · Vigilância: sem patch 1.0.2, anúncio de liga, mudança de API de Trade/poe.ninja; fontes oficiais (fórum 2212, poedb.tw/news, pathofexile2.com/community/patch-notes) continuam sem abrir, hotfixes só de um terceiro · Só informativo
- 2026-12-28 · Patch 1.0.1 (24/12 segundo MassivelyOP; poe2db diz que as notas saíram antes da hora): mods ofensivos de anéis/amuletos reforçados, amuletos novos Enriched Crimson e Enriched Bloodstone, 2 essences novas do Sanguar (Essence of the Sanguar, Bloodbound Essence), 2 mods de Puppet Master em Sceptres, "Armaments of Evil" vira escolha de Desecrated; Ato 5 só com ajustes visuais/monstros, sem mudança de quest ou recompensa; Trade/stash sem mudança de API · Só informativo; conferir com item real os amuletos novos (`Itens.py`/`Mercado.py`) e se `PlanejarCraft.py` precisa das 2 essences (Exige atualização leve); retestar a marcação por log no Ato 5 · https://massivelyop.com/2026/12/24/path-of-exile-2-releases-its-latest-patch-with-numerous-skill-changes-mechanical-updates-and-fewer-monkeys/ · https://poe2db.tw/Version_1.0.1
- 2026-12-28 · Staff tracker (24/12): tópico "Character NOT showing up" sugere que personagens do PoE2 ficam só na página de conta do PoE2 no site novo; sem impacto visto no programa · Só informativo · https://poedb.tw/news
- 2026-12-28 · Fontes oficiais da GGG (view-forum/2212, post 24252) ainda não abertas pela vigilância; tentar de novo na próxima · Só informativo
- 2026-12-21 · Patch 1.0.0c (17/12 segundo terceiro): moedas da liga renomeadas (Crimson Copper/Leather/Silver → Sanguar Resin/Thread/Oil); grep em `app/` não acha nenhum desses nomes · Só informativo · https://mein-mmo.de/path-of-exile-2-update-1-0-0-c-patch-notes/2/
- 2026-12-21 · GGG trancou os fóruns de Early Access do PoE2 em 14/12 (bugs no site novo); sem nota oficial nem hotfix achados em 19–21/12; tentar o site novo do PoE2 na próxima vigilância · Só informativo · https://poedb.tw/news
- 2026-12-18 · GGG "What We Are Working On" (15/12): 5 uniques reativados, 2 bases de amuleto exclusivas de Rogue Exile, essences com mods Vampiric; testar parser com item real de Rogue Exile · Só informativo (terceiro) · https://www.gamerfuzion.com/path-of-exile-2-what-we-are-working-on-army-gold-halved-veteran-elite-troops-shadow-traps-cyclone-buff/
- 2026-12-18 · Patch 1.0.0c (exército, 10 mapas de endgame, Sevira's Castle mais fácil, chefes do Ato 5 com mecânica alterada) · Só informativo (terceiro, não confirmado em fonte oficial; a vigilância ainda não leu nota oficial da GGG, tentar view-forum/2212) · mesma fonte acima
- 2026-12-15 · Client.txt da 1.0 grava `Set Source [(null)]` a cada troca de área; o programa esquecia o personagem e parava de marcar áreas (reproduzido no código) · Quebra algo · PR #12 (1.1.2, validar no jogo) · https://github.com/lifan-builds/poe2brain/issues/19
- 2026-12-15 · Trade: além do domínio, o caminho mudou de `/trade2/` para `/trade/` (o PR #11 já usa); a API `/api/trade2/data/` de `Mercado.py` não tem confirmação: testar junto · Só informativo (terceiro) · https://github.com/exile-center/better-trading/issues/192
- 2026-12-15 · Hotfix 1.0.0 #9, 1.0.0b e hotfixes #1–#3: skills, missões, liga e crashes, nada visto sobre Client.txt, itens ou Trade · Só informativo (terceiro) · https://pathofexile.gg/1-0-0b-patch-notes-restartless
- 2026-12-14 · Site de Trade do PoE2 mudou para `pathofexile2.com/trade` (relatos de usuários, não oficiais; `?q=` e redirecionamento não testados) · Quebra algo: `Mercado.trade_link` · PR #11 (rascunho, testar antes de juntar) · https://github.com/Kvan7/Exiled-Exchange-2/issues/1104
- 2026-12-14 · Classes da 1.0 "Tower/Crest Shields", "Targes", "One/Two Hand …" não casavam com os ossos abissais (lista de filtro, terceiro) · Quebra algo · corrigido no PR #11, conferir com item real · https://pathofexile.gg/full-release-item-filter-information
- 2026-12-14 · Documentação do poe.ninja pede que programas de desktop usem um servidor próprio e não usem endpoints fora da economia (sem data; pode não ser novo) · Exige decisão (ver "Decisões em aberto") · https://poe.ninja/docs/api
- 2026-12-14 · Hotfixes 1.0.0 #1 a #8 (11–13/12): crashes e balanceamento, nada sobre Client.txt, texto de item ou Trade · Só informativo (terceiro) · https://poe2k.com/db/patch-notes/hotfixes
- 2026-12-14 · poe.ninja já lista "Conquerors of Wraeclast" e "HC Conquerors of Wraeclast"; encerra o lembrete de 10/12 sobre a liga · Só informativo · https://poe.ninja/poe2/economy/conquerorsofwraeclast/expedition
- 2026-12-14 · +40 de Espírito: Gemcrust Skull na Blighted Crypt (Ato 5), como já está no `Atos.json`; falta confirmar no jogo · Só informativo (terceiro) · https://exiledb.com/guides/spirit-sources
- 2026-12-07 · GGG publica as notas da 1.0.0 (Atos 5 e 6, liga Conquerors of Wraeclast, personagem novo na liga) · Exige atualização · https://www.pathofexile.com/forum/view-thread/4023062
- 2026-12-07 · Interlúdios removidos, conteúdo "movido para outro lugar" (destino do +40 de Espírito não informado) · Quebra algo: `Atos.json` ainda cobra Holten, Barya e Doryani · https://www.poe2way.com/patch-notes/1.0.0
- 2026-12-07 · Atos 5 e 6 (24 áreas): nomes, códigos G5/G6 e textos de recompensa só confirmáveis no Client.txt · Exige atualização · https://exilesbase.com/poe2/patch-notes/1.0.0
- 2026-12-07 · Escudos divididos em Tower, Crest e Targes: conferir `Item Class` com item real (`Itens.py`, `Mercado.py`) · Exige conferência · https://exilesbase.com/poe2/patch-notes/1.0.0
- 2026-12-07 · Mods Desecrated não podem mais ser fraturados; texto de `PlanejarCraft.py` fica incompleto · Exige atualização (texto) · https://exilesbase.com/poe2/patch-notes/1.0.0
- 2026-12-07 · Missões do Ato 1 mudaram ("Finding the Forge", "Audience with the King"): rota a conferir · Exige conferência · https://exilesbase.com/poe2/patch-notes/1.0.0
- 2026-12-07 · Qualidade até 50%, joias sem chance de crítico, charms até 6 slots, mods de caster alterados · Só informativo · https://exilesbase.com/poe2/patch-notes/1.0.0
- 2026-12-10 · 1.0 abre em 11/12 às 16h de Brasília (fonte de terceiros) · Só informativo; conferir a liga selecionada no preço enquanto o poe.ninja não lista a nova · https://www.techtimes.com/articles/332454/20261210/path-exile-2-release-time-2-pm-et-friday-new-league-needs-new-characters.htm

## Histórico
- 2026-12-09 · 1.0.0 a 1.0.3 publicadas: programa Windows, instalador, nome Guia do Exilado,
  contato via variável, overlay por cima do jogo, atualização automática e ajustes visuais.
