# Guia do Exilado

Overlay para Path of Exile 2: craft guiado, preço, importação de builds (PoB2 e Build Planner),
habilidades e guia de campanha com leitura do log do jogo.

> Este produto não é afiliado nem endossado pela Grinding Gear Games.

## Para jogadores

Baixe `GuiaDoExilado-Setup-x.y.z.exe` na página **Releases** e execute. Não precisa de Python.

## Para quem desenvolve

```
app/                 código-fonte (Tkinter, só biblioteca padrão)
  Craft_Guiado.pyw   janela principal e ponto de entrada
  Itens.py           leitura do item e recomendação (sem interface)
  Mercado.py         poe.ninja, Trade e StashSage
  ImportarBuild.py   PoB2 e .build da GGG
  Campanha.py        guia de atos; LogCampanha.py lê o Client.txt
  testes.py          testes das funções sem interface
empacotamento/
  GuiaDoExilado.spec    receita do PyInstaller (gera a pasta com o .exe)
  versao.txt         metadados do .exe
  instalador.iss     instalador Inno Setup
construir.bat        gera tudo no Windows
.github/workflows/   gera tudo automaticamente no GitHub
```

Rodar pelo código: `py app\Craft_Guiado.pyw`
Testar: `py app\testes.py`
Gerar o programa: dê dois cliques em `construir.bat`.

### Nova versão

1. Mude `VERSION` em `app/Configuracao.py`, `AppVersion` em `empacotamento/instalador.iss`
   e os números de `empacotamento/versao.txt`.
2. Registre em `app/Mudancas.txt`.
3. Envie para `main`. O GitHub gera o instalador e publica a release `v` + VERSION.

O contato da API vem da variável `CONTATO` do repositório (Settings → Secrets and variables → Actions → Variables).
