# README

Catálogo web para consultar, editar e publicar regras orçamentárias guardadas num repositório GitHub. Destina-se às equipes que mantêm essas regras.

## Context & Problem

As regras orçamentárias estão em grafos de decisão (JSON) num repositório Git. Alterá-las à mão exige abrir arquivo por arquivo, alinhar versões e montar um relatório legível a partir do grafo.

* Reúne, num só lugar, equipes, pacotes e regras, no lugar de navegar a árvore do repositório.
* Quem escreve e quem consulta as regras usa a interface para criar, revisar, desativar e publicar.
* Registra o que mudou, guarda versões publicadas e gera um PDF do pacote ou das regras escolhidas.

> Este projeto lê e grava as regras orçamentárias num repositório GitHub e oferece editor visual, histórico de versões e exportação em PDF, para que as equipes não editem o JSON à mão.

## Features

* Lista equipes, pacotes e as regras de cada pacote.
* Abre um editor visual da regra e grava a alteração de volta no repositório.
* Publica uma versão e permite abrir versões anteriores e o histórico de mudanças.
* Agrupa regras em categorias e ativa ou desativa regras e pacotes.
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
  'GH_TOKEN=token-com-leitura-e-escrita' \
  'GH_ORGANIZATION=splor-mg' \
  'GH_CLIENT_ID=id-do-oauth-app' \
  'GH_CLIENT_SECRET=segredo-do-oauth-app' \
  'FRONTEND_ORIGIN=http://localhost:5173' > .env

# install dependencies
poetry install

# activate virtual env
eval $(poetry env activate)

# interface
cd ../frontend
npm install
```

A API lê `SOURCE_REPO` (`dono/repositorio`) e `GH_TOKEN` de `backend/.env`. O login usa um OAuth App do GitHub: `GH_ORGANIZATION` é o login da organização (só membros entram), e `GH_CLIENT_ID` / `GH_CLIENT_SECRET` são as credenciais do app. O callback a cadastrar no GitHub é `{FRONTEND_ORIGIN}/api/auth/callback`. Com o ambiente virtual ativo, em `backend/`:

```bash
python main.py
```

A API sobe na porta 8000. A interface, a partir de `frontend/`:

```bash
npm run dev
```

O Vite sobe na porta 5173 e encaminha `/api` para a API.

