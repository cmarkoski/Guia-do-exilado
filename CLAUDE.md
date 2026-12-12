# Guia do Exilado — instruções para o Claude

Overlay para Path of Exile 2 do Markoski (clã Asgard). Responda sempre em **português do Brasil**.
Código em `app/` (Python 3.12 + Tkinter, só biblioteca padrão). Empacotamento em `empacotamento/`
(PyInstaller + Inno Setup). Cada push na `main` gera o instalador no GitHub Actions e publica
a release `v` + `VERSION` de `app/Configuracao.py` — por isso **nada vai para a main sem passar
pela equipe** (ver abaixo).

## Regras do projeto
- Política da GGG: cada atalho faz uma única ação; nada de automação, leitura de memória do jogo,
  injeção ou envio de teclas ao jogo. Respeitar `Retry-After`/429 nas APIs. Aviso de não afiliação visível.
- Sem dados pessoais no código (o contato vem da variável `CONTATO` do repositório).
- Versão nova: `app/Configuracao.py` (VERSION), `empacotamento/instalador.iss` (AppVersion),
  `empacotamento/versao.txt`, `construir.bat` e uma entrada em `app/Mudancas.txt`.
- Lógica sem interface vai em módulos testáveis (`Itens.py`, `Mercado.py`…); testes em `app/testes.py`.
- Paleta e fontes em `app/Campanha.py` (BG, PANEL, EDGE, TEXT, MUTED, ACCENT; Georgia + Segoe UI).

## Formato do Atos.json
`app/Atos.json` tem `version` (entra na chave do progresso salvo: mudar a versão zera as marcações
daquele guia), `notice`, `sources` e `acts`. Cada ato:
- `name`: nome curto e único ("Ato 5"). Também entra na chave do progresso.
- `route` / `route_steps`: rota em texto; `tip`: dica do ato.
- `steps`: recompensas, na ordem da rota. A posição define a chave salva (`versão|ato|posição`),
  então **não reordene** steps de uma versão publicada. Cada step é uma string `"Área · instrução"`
  (várias áreas: `"A / B · ..."`) ou, quando dá recompensa, um objeto:
  `{"text": "Área · instrução", "reward": {"type": "resist_fire", "value": 10}, "log": "+10% to Fire Resistance"}`.
  - `reward.type`: `resist_fire`, `resist_cold`, `resist_lightning`, `resist_chaos`, `spirit`, `life`,
    `life_pct`, `mana_pct`, `passive` (value = pontos) ou `choice` (bônus de escolha, value 0).
  - `log` (opcional): texto exato em inglês de "X has received …" no Client.txt; marca o step sozinho
    quando aparece na área do título. Sem texto confirmado, não preencha: a marcação fica manual.
  - No código, leia steps só com `step_text`, `step_parts`, `step_zones` e `step_reward`.
- `zones` (opcional): rota em ordem, cada item
  `{"name": "<nome exato da área em inglês, como no Client.txt>", "objective": "<o que fazer, curto>", "optional": false}`.
  Se o nome no jogo em português for diferente, preencha também `"pt": "<nome em português>"` (fonte: poe2db.tw/pt);
  o leitor do log converte para o nome em inglês.
  A área é marcada como visitada quando o log mostra a entrada nela. Áreas `optional: true`
  aparecem na lista, mas não contam na barra de progresso.

`test_guia_bem_formado` confere o formato (`validate_guide`, em `app/Progresso.py`). As áreas e recompensas
reconhecidas no log (`ACT_BY_NAME`, `REWARD_BY_TEXT`) são montadas do Atos.json; não há lista para repetir no código.

**Atos 5 e 6** (desde a 1.1.0, guia "1.0 · Atos 1–6"): áreas e recompensas vieram de guias de jogadores
(`equipe/pesquisa-1.0.md`); os steps marcados "· a confirmar" não têm `log`. Pendente no Client.txt da 1.0:
prefixos G5/G6 em `ACT_CODES` (`app/LogCampanha.py`, ainda suposição), nomes exatos das áreas e textos "has received"
(ao preencher `log`, atualize `test_atos_5_e_6_sem_texto_de_log`).

Progresso salvo (`%APPDATA%\Guia do Exilado\Progresso_atos.json`), personagem em minúsculas:
`{"markoski": ["versão|ato|posição"], "#campanha": {"markoski": {"areas": ["versão|ato|area:<nome normalizado>"], "level": 12}}}`.
As recompensas ficam no formato antigo para que a 1.0.3 e anteriores leiam o mesmo arquivo. Arquivo corrompido
vira `Progresso_atos.corrompido-<data>.json`. `Log_do_jogo.json` guarda em `processed` o trecho do Client.txt já aplicado.
Áreas só são marcadas com o personagem confirmado desde o login (`CampaignLog`, em `app/LogCampanha.py`).

## A equipe
Seis agentes em `.claude/agents/`, coordenados pelo Claude principal da conversa:

| Agente | Papel | Escreve código? |
|---|---|---|
| **programa** | implementa funções e correções | sim, em branch |
| **revisa** | revisa o diff: bugs, segurança, política da GGG, clareza | não |
| **testa** | testes automáticos, roteiro de teste no Windows, validação | só testes |
| **aprimora** | pesquisa outras ferramentas e o jogo, propõe melhorias | não (propostas) |
| **design** | visual, ícones, artes, consistência da interface | sim, só interface/arte |
| **jogador** | avalia tudo como um jogador no meio da partida: praticidade, passos, clareza | não |

### Como eles conversam
1. **Quadro comum:** `equipe/QUADRO.md`. Todo agente lê o quadro antes de começar e, ao terminar,
   registra o que fez, decisões e pendências na sua seção, com data.
2. **Passagem de bastão:** todo relatório termina com um bloco
   `PASSAGEM → <agente>: <o que o próximo precisa saber/fazer>`. O coordenador entrega esse bloco
   ao agente seguinte (ou continua o mesmo agente com SendMessage, mantendo o contexto).
3. **Fluxo padrão de uma mudança:**
   `aprimora`/`design` (ideia, quando for o caso) → `programa` (branch `equipe/<tema>`) →
   `revisa` → volta ao `programa` se houver bloqueio → `testa` → `design` (prints) →
   `jogador` (usa como jogador e aponta atritos; o que for grave volta ao `programa`/`design`) →
   coordenador abre o pull request e só junta na `main` quando o Markoski aprovar.
4. **Modo econômico:** só o `programa` usa o modelo mais forte; os demais usam Sonnet. `revisa` e `testa`
   trabalham numa rodada só (o revisa também roda os testes). `jogador` só em mudanças grandes de tela.
   Delegar com instruções curtas e apontar os arquivos exatos, para o agente não ler o projeto inteiro.
5. Discordância entre agentes vai para a seção "Decisões em aberto" do quadro; quem decide é o Markoski.
