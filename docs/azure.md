# Fluxo de deploy

Este arquivo descreve o caminho completo de uma alteração de código até o site no ar. Ele serve para uma pessoa ou para um agente manter esse caminho funcionando.

Existem duas máquinas. Cada uma hospeda uma cópia do site por meio do EasyPanel. A máquina de homologação publica a branch `dev` e serve para as pessoas testarem. A máquina de produção publica a branch `main` e serve o site oficial. O código das duas cópias sai deste mesmo repositório. O que separa uma cópia da outra é a branch que a máquina acompanha, o endereço público e as variáveis gravadas no painel daquela máquina.

## O que cada nome significa

**Repositório.** A pasta do projeto versionada com Git e hospedada no GitHub. Um commit é um registro de uma alteração: ele guarda o conteúdo dos arquivos naquele momento e aponta para o commit anterior da mesma linha.

**Branch.** Uma linha de commits com um nome. Este fluxo usa três papéis:

- A branch da funcionalidade guarda o trabalho enquanto ele está em desenvolvimento. Quem abre o trabalho escolhe o nome. Essa branch não está cadastrada em nenhuma das duas máquinas.
- A branch `dev` é a linha publicada pela máquina de homologação.
- A branch `main` é a linha publicada pela máquina de produção.

**Push.** O envio de commits para o GitHub. As máquinas enxergam o código quando a branch que elas acompanham é atualizada no GitHub.

**Pull request.** Uma página no GitHub que propõe levar commits de uma branch para outra. A página mostra a diferença entre as duas branches e o resultado da verificação automática. A branch de destino só recebe esses commits quando alguém aceita a proposta.

**Merge.** A aceitação do pull request. Os commits passam a fazer parte da branch de destino. Para a máquina que acompanha essa branch, o merge é uma atualização de código.

**EasyPanel.** O painel instalado em cada máquina. Nele existe um app deste site, ligado a este repositório e a uma branch. Quando essa branch muda no GitHub, o painel baixa o commit novo, constrói o site e passa a servi-lo.

**Compose, imagem e container.** O arquivo `compose.yml`, na raiz deste repositório, descreve o app que o EasyPanel sobe. Esse arquivo declara um único serviço, de nome `web`. O `Dockerfile`, também na raiz, é a receita da imagem: um pacote com a interface compilada, a API em Python e o nginx. A máquina monta essa imagem na hora da implantação. O container é essa imagem em execução.

**Nginx.** O programa que recebe os pedidos do navegador dentro do container. Ele entrega os arquivos da interface e encaminha os endereços que começam com `/api/` para a API.

**Verificação automática.** O GitHub Actions, serviço do próprio GitHub, lê o arquivo `.github/workflows/ci.yml` e executa testes numa máquina temporária do GitHub. Essa máquina temporária é independente das duas máquinas do site. O resultado aparece na página do pull request.

**Homologação.** O site de teste. Fica na máquina que acompanha `dev`. As pessoas usam esse endereço para experimentar a funcionalidade antes de ela entrar no site oficial.

**Produção.** O site oficial. Fica na máquina que acompanha `main`.

**Implantação (deploy).** O ato da máquina baixar um commit, construir a imagem e colocar o container novo no ar no lugar da execução anterior.

**Variável de ambiente.** Um valor de configuração lido pelo programa ao iniciar, como o endereço público daquele site. Neste fluxo esses valores ficam no painel de cada máquina. Eles não ficam gravados nos commits.

Há ainda um segundo repositório, separado deste. Ele guarda as regras orçamentárias que o site lê e grava. O nome dele entra na variável `SOURCE_REPO` de cada máquina. Alterar uma branch deste repositório publica uma versão nova do site. Alterar o repositório das regras muda o conteúdo que o site mostra, sem por isso trocar a versão do site.

## Divisão entre as máquinas

Cada máquina tem o seu próprio EasyPanel, o seu próprio app e o seu próprio endereço. Um deploy numa máquina não mexe na outra: não há processo, disco nem painel compartilhado.

| | Homologação | Produção |
| --- | --- | --- |
| Função | site em que as pessoas testam | site oficial |
| Branch que o app acompanha | `dev` | `main` |
| Momento da implantação | o merge de um pull request atualiza `dev` | o merge de um pull request atualiza `main` |
| Receita de construção | `compose.yml`, `Dockerfile`, `nginx.conf`, `entrypoint.sh` | `compose.yml`, `Dockerfile`, `nginx.conf`, `entrypoint.sh` |
| Onde ficam endereço, segredos e repositório das regras | no painel desta máquina | no painel desta máquina |

A receita de construção é a mesma porque os dois arquivos estão neste repositório e as duas máquinas constroem a partir do commit da branch que cada uma acompanha. O commit de `dev` e o commit de `main` podem ser diferentes. Por isso o site de homologação e o site oficial podem mostrar versões diferentes do programa ao mesmo tempo. Eles ficam iguais no instante em que `main` recebe exatamente os commits que estão em `dev`.

No painel, o domínio do app aponta para o serviço `web` na porta 8080. Essa porta é a porta HTTP em que o nginx escuta dentro do container. O navegador usa o endereço público da máquina. O EasyPanel entrega esse tráfego ao serviço `web`.

## Do código novo até o site oficial

O desenho mostra a ordem. Cada caixa é um acontecimento. A seta seguinte só começa depois que o acontecimento anterior terminou.

```mermaid
flowchart TD
  feat[Branch da funcionalidade]
  prDev[Pull request com destino dev]
  ciDev[Verificação automática]
  dev[Merge atualiza a branch dev]
  homolog[Máquina de homologação implanta o site]
  uso[Pessoas testam no endereço de homologação]
  prMain[Pull request de dev para main]
  ciMain[Verificação automática]
  mainBranch[Merge atualiza a branch main]
  prod[Máquina de produção implanta o site]

  feat --> prDev --> ciDev --> dev --> homolog --> uso --> prMain --> ciMain --> mainBranch --> prod
```

1. Alguém cria a branch da funcionalidade e desenvolve nela. Os pushes dessa branch atualizam só essa linha no GitHub. Nenhuma das duas máquinas acompanha esse nome, então nenhum dos dois sites muda.

2. Quando a funcionalidade está pronta para teste, abre-se um pull request cujo destino é a branch `dev`. A origem é a branch da funcionalidade. A página do pull request passa a ser o lugar em que se vê o que entraria em homologação.

3. Abrir o pull request, e cada push novo na branch da funcionalidade enquanto o pedido está aberto, dispara a verificação automática. Na página do pedido aparecem duas tarefas, `frontend` e `backend`. As duas precisam terminar com sucesso. O que cada uma executa está na seção [A verificação automática](#a-verificação-automática).

4. Com as duas tarefas bem-sucedidas, alguém aceita o pull request. O merge grava esses commits na branch `dev`. Se uma tarefa falha, `dev` fica sem esses commits. A máquina de homologação, que só reage a uma mudança em `dev`, não recebe versão nova.

5. A atualização de `dev` é o sinal da máquina de homologação. O EasyPanel dessa máquina baixa o commit, constrói a imagem e coloca o container no ar. Os passos dessa construção estão na seção [O que a máquina faz ao implantar](#o-que-a-máquina-faz-ao-implantar). A partir daí o endereço de homologação serve essa versão.

6. As pessoas abrem o endereço de homologação e testam a funcionalidade. Este passo é humano. A verificação automática olha testes e a compilação da interface. Ela não substitui o uso do site.

7. Com o teste aceito, abre-se um segundo pull request. A origem é `dev` e o destino é `main`. Esse pedido contém cada commit que está em `dev` e está fora de `main`. Na ida para produção, o pedido leva a branch `dev` por inteiro. Por isso `dev` recebe uma funcionalidade quando ela está pronta para o teste das pessoas, e o merge de `dev` em `main` acontece quando tudo o que está em `dev` pode ir para o site oficial.

8. O pull request com destino `main` dispara de novo a verificação automática. As tarefas `frontend` e `backend` precisam passar nesse pedido. O merge em `main` espera esse resultado.

9. O merge atualiza a branch `main`. A máquina de produção acompanha `main`, então ela baixa esse commit, constrói a imagem e publica o site oficial. A funcionalidade passa a fazer parte da implantação oficial.

O primeiro pull request tem destino `dev`. O segundo tem origem `dev` e destino `main`. A branch da funcionalidade entra em produção por esse caminho, depois de ter sido publicada e testada em homologação.

`dev` e `main` são protegidas no GitHub por uma regra das branches: o merge do pull request fica bloqueado enquanto `frontend` ou `backend` estiver falhando ou ainda em execução. Essa regra é uma configuração do repositório no GitHub. Ela não está escrita dentro do `ci.yml`. O `ci.yml` só define o que executar. A regra da branch é o que impede o merge antes do sucesso.

Um push enviado direto para `dev` ou para `main`, sem pull request, atualiza a branch na hora. A máquina que acompanha essa branch implanta esse commit. O GitHub Actions até executa as mesmas tarefas depois do push, porque o workflow também escuta push em `dev` e em `main`, mas o EasyPanel não espera o fim dessas tarefas. A implantação e a verificação correm ao mesmo tempo, e o site pode ir ao ar com a verificação pendente ou com falha. O caminho descrito nos nove passos acima evita isso porque a verificação acontece no pull request, antes de a branch acompanhada mudar.

## A verificação automática

O arquivo `.github/workflows/ci.yml` manda o GitHub Actions rodar em dois casos:

- em todo pull request, qualquer que seja a branch de destino;
- em todo push cuja branch de destino no GitHub seja `dev` ou `main`.

São duas tarefas independentes. O pull request só está aprovado quando as duas terminam com sucesso.

A tarefa `frontend` trabalha na pasta `frontend/`, com Node 22:

- `npm ci` instala as dependências da interface nas versões travadas pelo `package-lock.json`;
- `npm test` executa os testes da interface;
- `npm run build` gera os arquivos estáticos da interface, para descobrir se essa geração quebra.

A tarefa `backend` trabalha na pasta `backend/`, com Python 3.13:

- instala o Poetry e, com ele, as dependências travadas pelo `poetry.lock`;
- `poetry run ruff check` analisa o código Python em busca de erros que o Ruff reconhece;
- `poetry run pytest` executa os testes da API.

Essas tarefas usam uma máquina limpa do GitHub. Elas não leem o `.env` das máquinas de homologação e produção, e não publicam o site.

Elas também não constroem a imagem Docker. A construção da imagem acontece depois, na máquina que implanta. Uma verificação verde significa que os testes e a geração da interface passaram na máquina do GitHub. O sucesso do `Dockerfile` e do `compose.yml` aparece no log de build do EasyPanel e no healthcheck do container.

O estágio de build da interface no `Dockerfile` usa `node:22`. O job `frontend` do CI também pede Node 22. Os dois arquivos declaram essa versão por conta própria: ao mudar uma, a outra precisa da mesma mudança.

## O que a máquina faz ao implantar

Homologação e produção seguem os mesmos passos. Muda a máquina e a branch observada: `dev` numa, `main` na outra.

1. O app no EasyPanel está com deploy automático ligado e com a fonte Git apontando para este repositório, na branch daquela máquina.
2. Quando a branch muda, o painel baixa esse commit.
3. Ele sobe o que está descrito em `compose.yml`: construir o serviço `web` com o `Dockerfile` e iniciar o container com reinício automático (`restart: unless-stopped`).
4. A construção tem dois estágios, escritos no `Dockerfile`. No primeiro, as dependências da interface são instaladas e `npm run build` gera os arquivos estáticos. No segundo, a imagem final instala a API Python, o nginx e as fontes usadas na geração de PDF, copia o código da API, copia os arquivos estáticos para a pasta que o nginx serve e copia `nginx.conf` e `entrypoint.sh`.
5. Ao iniciar, `entrypoint.sh` sobe a API com uvicorn em `127.0.0.1:8000` e sobe o nginx em primeiro plano. O nginx escuta na porta 8080. Pedidos à raiz e às páginas da interface saem dos arquivos estáticos. Pedidos a `/api/` são repassados à API. O container publica só a porta 8080. A porta 8000 fica interna.
6. O healthcheck definido em `compose.yml` roda dentro do container. Um script Python tenta abrir `http://127.0.0.1:8080/` e `http://127.0.0.1:8000/auth/me`. A página inicial precisa responder. Na rota da API, uma resposta de código menor que 500 conta como sucesso: sem sessão, `/auth/me` responde com erro de autenticação, e isso basta para mostrar que o processo da API está de pé. Código 500 ou maior, ou falha de conexão, faz o healthcheck falhar. Docker marca então o container como unhealthy. O intervalo é de 30 segundos, com 20 segundos de folga na subida, timeout de 5 segundos e 3 tentativas.

O domínio configurado no app aponta para `web` na porta 8080. Visitantes usam o endereço público daquela máquina. Esse endereço é o valor de `FRONTEND_ORIGIN` no painel da mesma máquina.

## Variáveis de ambiente

Cada máquina tem o seu conjunto de variáveis, no Environment do serviço, no EasyPanel. A opção de criar o arquivo `.env` a partir desse Environment fica ligada, porque a API chama `load_dotenv()` ao iniciar e lê esse arquivo.

Os nomes aceitos estão em `.env.example`, na raiz do repositório. O exemplo traz valores fictícios. Os valores reais existem só no painel da máquina. O arquivo `.env` local não entra nos commits. O `.dockerignore` lista `.env` e `**/.env`, então um `.env` que esteja na pasta no momento do build também fica de fora da imagem. A execução usa o `.env` que o EasyPanel monta naquela máquina.

O significado de cada uma:

- `SOURCE_REPO` é o repositório das regras orçamentárias, no formato `dono/repositorio` ou como URL do GitHub. É outro repositório, não este.
- `FRONTEND_ORIGIN` é o endereço público desta máquina, com `https://` e sem barra no final. A API monta o retorno do login como `{FRONTEND_ORIGIN}/api/auth/callback`.
- `GH_ORGANIZATION` é o login da organização no GitHub. Entram no site membros dessa organização.
- `GH_APP_ID`, `GH_APP_INSTALLATION_ID` e `GH_APP_PRIVATE_KEY` identificam a instalação do GitHub App que lê e grava o repositório das regras.
- `GH_APP_CLIENT_ID` e `GH_APP_CLIENT_SECRET` são as credenciais desse mesmo App usadas no login das pessoas.

`GH_APP_PRIVATE_KEY` é colada numa linha só. Cada quebra de linha da chave original vira os dois caracteres `\n`.

No cadastro do GitHub App usado por aquela máquina, a URL de callback autorizada é exatamente `{FRONTEND_ORIGIN}/api/auth/callback`. Homologação e produção têm origens diferentes, então cada origem precisa estar autorizada no App que aquela máquina usa.

Duas máquinas podem usar Apps diferentes. Nesse caso os cinco valores `GH_APP_*` diferem. Elas também podem apontar `SOURCE_REPO` para repositórios de regras diferentes, de modo que um teste em homologação não grave nas regras do site oficial.

Copiar o bloco de variáveis de uma máquina para a outra faz o login voltar para o endereço errado, ou faz um site ler e gravar o repositório de regras do outro ambiente.

## Configuração em que este fluxo funciona

O fluxo deste arquivo está de pé quando todas as condições abaixo são verdadeiras ao mesmo tempo.

No GitHub, neste repositório:

- `.github/workflows/ci.yml` dispara em pull request e em push nas branches `dev` e `main`.
- As tarefas se chamam `frontend` e `backend` e executam os comandos descritos acima.
- As branches `dev` e `main` exigem essas duas tarefas verdes antes de aceitar o merge de um pull request.
- O código entra em `dev` por pull request vindo da branch da funcionalidade.
- O código entra em `main` por pull request vindo de `dev`, depois do teste no site de homologação.

Na máquina de homologação:

- o app Compose usa este repositório;
- a branch acompanhada é `dev`;
- o deploy automático está ligado;
- o domínio aponta para o serviço `web` na porta 8080;
- as variáveis são as da homologação, com `FRONTEND_ORIGIN` igual ao endereço público dessa máquina.

Na máquina de produção:

- o app Compose usa este repositório;
- a branch acompanhada é `main`;
- o deploy automático está ligado;
- o domínio aponta para o serviço `web` na porta 8080;
- as variáveis são as de produção, com `FRONTEND_ORIGIN` igual ao endereço público dessa máquina.

No repositório, o serviço do `compose.yml` se chama `web` e expõe a porta 8080, porque é esse o alvo do domínio nas duas máquinas.

## Quando o fluxo deixa de ser este

Cada item abaixo é um desvio concreto e o efeito visível.

- A máquina de homologação passa a acompanhar uma branch que não é `dev`, ou a de produção passa a acompanhar uma branch que não é `main`. O site daquela máquina deixa de corresponder ao degrau descrito aqui.
- Uma das máquinas passa a acompanhar a branch de uma funcionalidade. O site publica trabalho que ainda não passou pelo pull request de `dev` ou de `main`.
- Alguém faz push direto em `dev` ou em `main`. A máquina correspondente implanta sem esperar a verificação do pull request.
- A regra da branch que exige `frontend` e `backend` é removida. O merge passa a ser possível com tarefa falha, e o merge implanta esse commit.
- O deploy automático é desligado. A branch muda no GitHub e o site daquela máquina fica no commit que estava no ar.
- O domínio deixa de apontar para `web` na porta 8080, ou o serviço no `compose.yml` deixa de se chamar `web` ou deixa de expor a porta 8080. O build pode terminar e o endereço público deixa de chegar ao nginx.
- `FRONTEND_ORIGIN` fica diferente do endereço público daquela máquina, ou o callback correspondente não está cadastrado no GitHub App. O site abre e o login falha ou volta para outro endereço.
- As variáveis de uma máquina são coladas na outra. Homologação e produção passam a compartilhar endereço de login ou repositório de regras.

Uma alteração do nome do serviço, da porta, das branches acompanhadas, do caminho do workflow ou do conjunto de tarefas precisa ser feita nas duas máquinas, na regra das branches no GitHub e neste arquivo, no mesmo passo. Com uma ponta diferente das outras, a verificação pode ficar verde e o site publicar outra coisa, ou a branch no GitHub e o site no ar podem apontar para commits diferentes.
