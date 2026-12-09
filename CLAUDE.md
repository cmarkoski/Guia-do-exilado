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
- `steps`: recompensas, no formato `"Área · instrução"` (várias áreas: `"A / B · ..."`). A ordem
  define a chave salva (`versão|ato|posição`), então **não reordene** steps de uma versão publicada.
  Bônus permanentes são reconhecidos pelo texto em português (`app/Progresso.py`, `PERMANENT`):
  `+10% de resistência a fogo|gelo|raio|caos`, `+30 de Espírito`, `+20 de vida máxima`,
  `+5% de vida máxima`, `+5% de mana máxima`, `pontos de passiva`, `livro de passivas`.
- `zones` (opcional): rota em ordem, cada item
  `{"name": "<nome exato da área em inglês, como no Client.txt>", "objective": "<o que fazer, curto>", "optional": false}`.
  A área é marcada como visitada quando o log mostra a entrada nela. Áreas `optional: true`
  aparecem na lista, mas não contam na barra de progresso. Cada nome deve estar também em
  `ACT_AREAS` de `app/LogCampanha.py` (na posição do ato) — o teste `test_todas_as_areas_do_log_estao_na_rota`
  confere isso. Ato novo: acrescente a linha em `ACT_AREAS`, o ato no Atos.json e, se houver
  texto exato da recompensa no log, a entrada em `REWARDS`.

Progresso salvo (`%APPDATA%\Guia do Exilado\Progresso_atos.json`), por personagem em minúsculas:
`{"rewards": [...], "areas": ["versão|ato|area:<nome normalizado>"], "level": 12}`. O formato
antigo (lista de recompensas) continua sendo lido.

## A equipe
Cinco agentes em `.claude/agents/`, coordenados pelo Claude principal da conversa:

| Agente | Papel | Escreve código? |
|---|---|---|
| **programa** | implementa funções e correções | sim, em branch |
| **revisa** | revisa o diff: bugs, segurança, política da GGG, clareza | não |
| **testa** | testes automáticos, roteiro de teste no Windows, validação | só testes |
| **aprimora** | pesquisa outras ferramentas e o jogo, propõe melhorias | não (propostas) |
| **design** | visual, ícones, artes, consistência da interface | sim, só interface/arte |

### Como eles conversam
1. **Quadro comum:** `equipe/QUADRO.md`. Todo agente lê o quadro antes de começar e, ao terminar,
   registra o que fez, decisões e pendências na sua seção, com data.
2. **Passagem de bastão:** todo relatório termina com um bloco
   `PASSAGEM → <agente>: <o que o próximo precisa saber/fazer>`. O coordenador entrega esse bloco
   ao agente seguinte (ou continua o mesmo agente com SendMessage, mantendo o contexto).
3. **Fluxo padrão de uma mudança:**
   `aprimora`/`design` (ideia, quando for o caso) → `programa` (branch `equipe/<tema>`) →
   `revisa` → volta ao `programa` se houver bloqueio → `testa` → `design` (prints) →
   coordenador abre o pull request e só junta na `main` quando o Markoski aprovar.
4. Discordância entre agentes vai para a seção "Decisões em aberto" do quadro; quem decide é o Markoski.
