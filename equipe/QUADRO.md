# Quadro da equipe — Guia do Exilado

Leia antes de começar. Ao terminar, escreva na sua seção (data, o que fez, o que falta).
Mantenha curto: resumos, não logs. Itens resolvidos vão para "Histórico" com uma linha.

## Em andamento
- (vazio)

## Decisões em aberto (o Markoski decide)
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
### revisa
- Revisar o fluxo de atualização automática (`app/Atualizacao.py`) com olhar de segurança.
### testa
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
### design
- Validar nos prints: barra de título escura (Win 11), ilustrações largas, modo compacto transparente.

## Histórico
- 2026-12-09 · 1.0.0 a 1.0.3 publicadas: programa Windows, instalador, nome Guia do Exilado,
  contato via variável, overlay por cima do jogo, atualização automática e ajustes visuais.
