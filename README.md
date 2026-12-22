# Regras orçamentárias

Catálogo web para consultar, editar e publicar regras orçamentárias guardadas como grafos de decisão (JSON / JDM) num repositório GitHub. As equipes deixam de abrir arquivo por arquivo: a aplicação lista equipes, pacotes e regras, grava as alterações de volta no Git e gera PDF e histórico de versões.

Não há banco de dados neste repositório. O repositório GitHub indicado por `SOURCE_REPO` é a fonte da verdade. A API mantém um catálogo em memória e o atualiza quando alguém grava por aqui ou quando a branch padrão muda no GitHub.

## Funcionalidades

- Login com a conta GitHub da organização, via GitHub App. Só entra quem é membro da organização configurada em `GH_ORGANIZATION`.
- Lista equipes e pacotes, cria e renomeia os dois, e ativa ou desativa cada um.
- Abre o grafo da regra no editor visual (`@gorules/jdm-editor`) e grava o JSON de volta no repositório.
- Cria, renomeia e exclui regras. A exclusão é recusada quando outra regra do pacote ainda aponta para ela.
- Publica uma versão (`major` ou `patch`) e consulta versões anteriores, o changelog e as mudanças ainda não publicadas.
- Agrupa regras em etiquetas (criar, editar, apagar e atribuir).
- Gera um PDF do pacote ou de regras escolhidas.
- Administradores da organização mapeiam times do GitHub para equipes do catálogo em Configurações.

Alterações de conteúdo só são aceitas na versão `atual` (a branch padrão do repositório de regras). Versões publicadas são somente leitura.

## Stack

**Backend**

- Python 3.13+ (`backend/pyproject.toml`: `>=3.13,<4.0`)
- [Poetry](https://python-poetry.org/) 2
- FastAPI, Uvicorn, Pydantic 2
- `fpdf2` para o PDF, `aiohttp` para baixar blobs em paralelo, `PyJWT` para o JWT do GitHub App, `cachetools` para cache em memória

**Frontend**

- React 19, TypeScript, Vite 8
- React Router 8 e TanStack Query 5
- Editor de grafos `@gorules/jdm-editor`
- Vitest e Testing Library

**Infraestrutura**

- Imagem única (`Dockerfile`): build do frontend, API em Python 3.13 e nginx na porta 8080
- `compose.yml` com um serviço `web`, usado pelo EasyPanel
- Homologação acompanha a branch `dev`; produção acompanha a `main`. O caminho de deploy está em [docs/azure.md](docs/azure.md)
- CI em `.github/workflows/ci.yml`: Vitest e build do frontend; Ruff e pytest do backend

## Arquitetura

O navegador fala com o nginx (ou, em desenvolvimento, com o Vite). Pedidos em `/api` seguem para a API FastAPI. A API lê e grava `SOURCE_REPO` com um installation token do GitHub App. O login da pessoa usa o mesmo App (Client ID e Client Secret) e grava a sessão em cookies `httponly`.

```mermaid
flowchart LR
  browser[Navegador]
  nginx[nginx ou Vite]
  api[FastAPI]
  ghApp[GitHub App]
  repo[Repositório SOURCE_REPO]
  org[Organização GitHub]

  browser -->|páginas e /api| nginx
  nginx -->|sem o prefixo /api| api
  api -->|installation token| ghApp
  ghApp --> repo
  browser -->|OAuth do App| org
  api -->|identidade e times| org
```

Detalhe de diretórios, cache e fluxo de gravação: [docs/ARQUITETURA.md](docs/ARQUITETURA.md). O contrato e o verificador do repositório de regras estão em [docs/integridade-repositorio.md](docs/integridade-repositorio.md).

## Pré-requisitos

- Python 3.13 ou superior e Poetry
- Node.js 22 para a interface. O CI (`.github/workflows/ci.yml`) e a imagem Docker (`FROM node:22`) usam essa mesma linha. O Vite deste projeto exige `^20.19.0` ou `>=22.12.0`.

- Um GitHub App instalado na organização, com permissão de ler e gravar o repositório das regras e de ler membros da organização. Variáveis e cadastro do callback: [docs/CONFIGURACAO.md](docs/CONFIGURACAO.md)

## Rodar manualmente

Na raiz do repositório:

```bash
cd backend
poetry install
poetry run python main.py
```

A API sobe em `http://127.0.0.1:8000`. O `load_dotenv()` lê `backend/.env` quando o processo é iniciado nesse diretório. Modelo das variáveis: [.env.example](.env.example). `SOURCE_REPO` precisa ser a URL do repositório (`https://github.com/dono/repositorio`).

> **Atenção:** um valor no formato `dono/repositorio`, sem `https://`, não é interpretado como dono e nome por `backend/load/load_tree.py`. O parser usa `urllib.parse.urlparse`.

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

O Vite sobe em `http://localhost:5173` e encaminha `/api` para `http://127.0.0.1:8000`, removendo o prefixo `/api` (`frontend/vite.config.ts`).

Atalhos do backend, dentro de `backend/` com o ambiente do Poetry:

```bash
poetry run task lint
poetry run task test
```

No frontend: `npm test` e `npm run build`.

## Rodar com Docker

O `compose.yml` descreve o serviço `web` e lê o arquivo `.env` da raiz (não o `backend/.env`). A imagem escuta na porta 8080 dentro do container. O arquivo versionado usa `expose`, sem `ports`: no EasyPanel o domínio aponta para essa porta.

Para abrir a mesma imagem na máquina local:

```bash
docker build -t regras-orcam .
docker run --rm -p 8080:8080 --env-file .env regras-orcam
```

A interface fica em `http://localhost:8080`. A API continua em `127.0.0.1:8000` só dentro do container; por fora ela aparece em `/api`.

> **Atenção:** `docker compose up` sozinho, com o `compose.yml` atual, não publica a porta 8080 no host.

## Documentação

- [Arquitetura](docs/ARQUITETURA.md)
- [Configuração e variáveis de ambiente](docs/CONFIGURACAO.md)
- [API](docs/API.md)
- [Frontend](docs/FRONTEND.md)
- [Deploy (EasyPanel, branches e CI)](docs/azure.md)

`docs/features/` e `docs/fixes/` são notas de implementação já existentes. `INICIALIZACAO/` descreve a árvore do repositório de regras; o aplicativo não lê essa pasta em tempo de execução.
