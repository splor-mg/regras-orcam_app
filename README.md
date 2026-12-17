# README

Catálogo web para consultar, editar e publicar regras orçamentárias guardadas num repositório GitHub. Destina-se às equipes que mantêm essas regras.

## Context & Problem

As regras orçamentárias estão em grafos de decisão (JSON) num repositório Git. Alterá-las à mão exige abrir arquivo por arquivo, alinhar versões e montar um relatório legível a partir do grafo.

* Reúne, num só lugar, equipes, pacotes e regras, no lugar de navegar a árvore do repositório.
* Quem escreve e quem consulta as regras usa a interface para criar, revisar, excluir e publicar.
* Registra o que mudou, guarda versões publicadas e gera um PDF do pacote ou das regras escolhidas.

> Este projeto lê e grava as regras orçamentárias num repositório GitHub e oferece editor visual, histórico de versões e exportação em PDF, para que as equipes não editem o JSON à mão.

## Features

* Lista equipes, pacotes e as regras de cada pacote.
* Abre um editor visual da regra e grava a alteração de volta no repositório.
* Publica uma versão e permite abrir versões anteriores e o histórico de mudanças.
* Agrupa regras em etiquetas, exclui regras e ativa ou desativa pacotes.
* Exporta um PDF de uma ou mais regras da versão escolhida.

## Prerequisites

- [Python 3.13+](https://www.python.org/).
- [Poetry](https://python-poetry.org/docs/#installation).
- [Node.js 22+](https://nodejs.org/), para a interface.

## Setup

Clone the repo and install dependencies:

```bash
# clone the repo
git clone git@github.com:splor-mg/regras-orcam_app.git
cd regras-orcam_app

# backend
cd backend

# create env file
printf '%s\n' \
  'SOURCE_REPO=org/repositorio-das-regras' \
  'GH_ORGANIZATION=splor-mg' \
  'FRONTEND_ORIGIN=http://localhost:5173' \
  'GH_APP_ID=id-do-github-app' \
  'GH_APP_INSTALLATION_ID=id-da-instalacao' \
  'GH_APP_PRIVATE_KEY=.github-app.pem' \
  'GH_APP_CLIENT_ID=client-id-do-github-app' \
  'GH_APP_CLIENT_SECRET=client-secret-do-github-app' > .env

# install dependencies
poetry install

# activate virtual env
eval $(poetry env activate)

# interface
cd ../frontend
npm install
```

A API lê `SOURCE_REPO` (`dono/repositorio`) de `backend/.env`. Tudo passa pelo GitHub App: instalação (`GH_APP_ID`, `GH_APP_INSTALLATION_ID`, `GH_APP_PRIVATE_KEY`) para ler e gravar o repositório, e Client ID/Secret do mesmo App (`GH_APP_CLIENT_ID`, `GH_APP_CLIENT_SECRET`) para o login. `GH_ORGANIZATION` é o login da organização (só membros entram). No App, cadastre o callback `{FRONTEND_ORIGIN}/api/auth/callback`, ative a identificação de usuários e conceda **Members: Read-only** na organização e **Contents** no repositório. Com o ambiente virtual ativo, em `backend/`:

```bash
python main.py
```

A API sobe na porta 8000. A interface, a partir de `frontend/`:

```bash
npm run dev
```

O Vite sobe na porta 5173 e encaminha `/api` para a API.

## Deploy

Homologação e produção usam o mesmo `compose.yml`. No EasyPanel, crie um serviço Compose com a fonte Git deste repositório: a máquina de homologação acompanha a branch `dev` e a de produção acompanha a `main`. No domínio do serviço, aponte para `web` na porta 80.

As variáveis ficam no Environment do serviço, a partir de `.env.example`, com a criação do arquivo `.env` ligada. `FRONTEND_ORIGIN` é a URL pública daquela máquina (`https://...`, sem barra no final). Cadastre `{FRONTEND_ORIGIN}/api/auth/callback` no GitHub App. `GH_APP_PRIVATE_KEY` entra numa linha só, com `\n` no lugar de cada quebra de linha. Esses valores permanecem no painel de cada máquina.

