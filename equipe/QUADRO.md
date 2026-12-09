# Quadro da equipe — Guia do Exilado

Leia antes de começar. Ao terminar, escreva na sua seção (data, o que fez, o que falta).
Mantenha curto: resumos, não logs. Itens resolvidos vão para "Histórico" com uma linha.

## Em andamento
- `equipe/atos` · acompanhamento de progresso da campanha (programa → aguarda revisa).

## Decisões em aberto (o Markoski decide)
- Migrar a interface de Tkinter para Qt (PySide6)? Ganha transparência real e visual moderno; custa reescrever as telas.

## Pendências por agente
### programa
- Atualização para o PoE2 1.0 (Atos 5 e 6) — tarefa agendada para 12/12 prepara rascunho em PR.
- 2026-12-09 · Branch `equipe/atos`: progresso da campanha. `zones` no Atos.json (Atos 1–4 e interlúdios,
  formato no CLAUDE.md), áreas visitadas e nível por personagem (`app/Progresso.py`), evento de nível no log
  (só inglês), tela "O que falta" (barra por ato, recompensas atrasadas em destaque, resumo dos bônus
  permanentes) e modo compacto com objetivo + próxima área. 31 testes ok. Falta: validar no Windows/jogo;
  texto em português do aviso de nível; marcar `optional` foi decisão minha (Mud Burrow, Freythorn,
  Venom Crypts, Azak Bog, Wolvenhold) — conferir. Para a 1.0: preencher `zones` dos Atos 5 e 6.
- 2026-12-09 · `equipe/atos`, correções da revisão: áreas só com personagem confirmado, progresso compatível com a
  1.0.3, steps com `reward`/`log`, índices do Atos.json. Falta validar no Client.txt real (login, "(null)", G5/G6).
### revisa
- Revisar o fluxo de atualização automática (`app/Atualizacao.py`) com olhar de segurança.
### testa
- Montar o teste automático no GitHub Actions: instalar, abrir, janela falsa "Path of Exile 2",
  copiar itens de exemplo, print de cada tela, conferir o log.
- Quando houver acesso ao PC do Markoski: validar overlay por cima do jogo, Client.txt real e atualização pelo botão.
### aprimora
- Comparar com Exiled Exchange 2, Exile-UI e Craft of Exile 2 e listar o que falta, em ordem de valor.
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

## Histórico
- 2026-12-09 · 1.0.0 a 1.0.3 publicadas: programa Windows, instalador, nome Guia do Exilado,
  contato via variável, overlay por cima do jogo, atualização automática e ajustes visuais.
