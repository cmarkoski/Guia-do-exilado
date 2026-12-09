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
