# Migração das regras de produção para homologação

Este arquivo explica como copiar o catálogo de regras orçamentárias do repositório de produção para o repositório de homologação. A cópia substitui o conteúdo de homologação pelo de produção, inclusive o histórico de versões publicadas.

Ele serve para uma pessoa e para um agente. Quem for executar não precisa ter participado do projeto: cada termo está definido aqui, e os comandos estão na ordem em que devem ser executados.

O nome do arquivo (`prod-dev`) indica o sentido dos ambientes: produção vai para o ambiente de desenvolvimento, que neste projeto se chama homologação. O sentido inverso não faz parte deste procedimento.

## Regras que não se abrem exceção

1. O sentido é um só: o repositório de regras de **produção** é a origem; o repositório de regras de **homologação** é o destino.
2. Nenhum comando deste arquivo envia commits, tags ou branches para o repositório de produção.
3. A cópia leva os commits como eles são. Cada commit conserva o identificador que já tem em produção. Não se exporta JSON para gravar um commit novo.
4. Não se usa `git push --mirror`.
5. Não se muda `SOURCE_REPO`, `FRONTEND_ORIGIN` nem qualquer outra variável das máquinas.
6. Não se mistura este procedimento com o deploy do site. Deploy do site está em [azure.md](azure.md).
7. A homologação fica parada enquanto as refs são atualizadas. A produção continua no ar.
8. Se um `git push` for recusado, o procedimento para. Não se troca o destino, não se apaga o backup e não se cria um commit "para corrigir" a cópia.

## Dois repositórios que não se confundem

Existem dois produtos Git distintos.

**O repositório do aplicativo** é este, o que contém `backend/`, `frontend/`, `Dockerfile` e este arquivo. Ele guarda o programa: a API e a interface. Homologação e produção do *site* são duas máquinas que constroem esse programa. A máquina de homologação acompanha a branch `dev`. A máquina de produção acompanha a branch `main`. Esse fluxo está em [azure.md](azure.md). Copiar `dev` para `main`, ou o contrário, publica uma versão nova do *programa*. Não copia regras.

**O repositório de regras** guarda o catálogo que o programa lê e grava: equipes, pacotes, grafos, changelog, etiquetas e o mapa de acessos. Não há banco relacional. O arquivo indicado pela variável `SOURCE_REPO` é a fonte da verdade daquele ambiente. Cada máquina tem a sua própria `SOURCE_REPO`. A de produção aponta para o repositório de regras oficial. A de homologação aponta para o repositório de regras de teste. Um teste gravado na homologação fica no repositório de teste e não altera o oficial.

Este documento só mexe nos dois repositórios de regras.

Os nomes previstos para esses repositórios são:

| Ambiente | Papel | Nome previsto do repositório |
| --- | --- | --- |
| Produção | origem, só leitura neste procedimento | `regras_orcamentarias_splormg` |
| Homologação | destino, será reescrito | `regras-teste` |

Os dois ficam na organização cujo login está em `GH_ORGANIZATION` no painel de cada máquina. A URL que vale no dia da migração é a de `SOURCE_REPO` naquele painel, não um nome lembrado de memória, não o `backend/.env` de um computador de desenvolvimento e não a tabela acima se ela divergir do painel. Se o painel mostrar outro nome, use o painel e anote a divergência no registro da migração.

Como reconhecer um repositório de regras: na raiz da branch padrão existe o arquivo `rules/_meta.json`. O repositório do aplicativo não tem esse arquivo na raiz. Ele tem `backend/main.py`. Se o clone tiver `backend/main.py` na raiz da branch padrão, o clone é o do aplicativo e o procedimento para ali.

## Palavras usadas aqui

**Commit.** Um registro imutável de uma árvore de arquivos. Aponta para o commit anterior da mesma linha. Tem um identificador, o SHA, que é uma soma do conteúdo. O mesmo conteúdo e o mesmo pai produzem o mesmo SHA. Por isso o mesmo commit pode existir nos dois repositórios com o mesmo identificador.

**Branch.** Um nome que aponta para um commit e anda quando alguém grava em cima dele. A branch que o aplicativo trata como versão atual é a branch padrão do repositório de regras, seja qual for o nome dela (`main` ou outro). O aplicativo pergunta esse nome ao GitHub. Ele não está fixo no código.

**Branch padrão.** A branch que o GitHub marca como principal daquele repositório. O aplicativo chama a ponta dela de versão `atual`. A palavra `atual` não é uma tag e não é um nome de branch. Está definida como `HEAD_VERSION` em `backend/load/helpers.py`.

**Tag.** Outro nome apontando para um commit, usado aqui como número de versão publicado. O aplicativo cria tags leves: a ref `refs/tags/{id do pacote}/vX.Y.ZZ` aponta direto para o commit, sem objeto de tag anotada. Exemplo de forma: `refs/tags/16a2d704637f9617/v0.1.00`. O id é o da pasta do pacote, não o nome visível e não o id da equipe. O formato que a tela grava é `vX.Y.ZZ`, com o patch em dois dígitos.

**Ref.** O nome completo no Git: `refs/heads/main` para uma branch, `refs/tags/16a2d704637f9617/v0.1.00` para uma tag. "Atualizar uma ref" significa fazer esse nome passar a apontar para outro SHA. Os arquivos em si viajam junto quando o SHA ainda não existe no destino.

**Fast-forward.** A ponta nova já contém a ponta antiga na sua história. A branch só anda para a frente. O aplicativo grava assim: `_update_ref` em `backend/load/github_write.py` envia o SHA novo sem pedir force. Se a ponta remota não for ancestral do commit novo, o GitHub recusa e a API trata isso como conflito.

**Force push.** Atualizar uma branch para um SHA que não contém a ponta atual. A ponta antiga deixa de ser a branch. Os commits que só existiam nela continuam no GitHub enquanto alguma ref ainda apontar para eles. Este procedimento faz isso no destino quando a homologação divergiu, porque o objetivo é a ponta de homologação passar a ser a ponta de produção, e não a soma das duas histórias.

**SHA.** Os 40 caracteres hexadecimais (ou a forma curta) que identificam um commit. Duas refs com o mesmo SHA são o mesmo commit.

**GitHub App.** A identidade de máquina que o site usa para ler e gravar o repositório de regras. O token de login da pessoa só diz quem está na sessão. Quem cria o commit e move a branch padrão, no uso diário, é o App daquela máquina, com o installation token. Dentro do commit, autor e committer ficam com o nome e o e-mail da pessoa logada (`{id}+{login}@users.noreply.github.com`). A proteção da branch, quando existir, distingue o App da pessoa pela credencial da chamada, não pelo nome escrito no commit.

**Ruleset.** Regra configurada no GitHub, fora do código deste repositório, sobre o que pode ser enviado a uma branch ou a uma tag. Pode exigir pull request, bloquear force push e bloquear apagar refs. Uma lista de bypass isenta atores escolhidos. O bypass que libera a migração é o modo que isenta a regra por completo. O modo que só dispensa revisão ainda exige um pull request, e este procedimento não abre pull request.

**EasyPanel.** O painel de cada máquina, descrito em [azure.md](azure.md). Cada máquina tem o seu. Parar o app de homologação não para o de produção.

## O que a tela considera uma versão

A versão `atual` é a ponta da branch padrão. Dá para editar regras ali. Linhas do `changelog.json` ainda sem o campo `version` aparecem como "Aguardando release".

Publicar é outra ação. O aplicativo escolhe o próximo número, grava esse número nas linhas que estavam sem versão, cria um commit e cria a tag `{id do pacote}/{número}`. A função `_publish_tag` em `backend/load/mutations.py` só cria a ref. Se o GitHub responde que a tag já existe, o aplicativo considera a publicação feita e não move a tag para outro SHA. Uma versão já publicada fica parada naquele commit.

A lista de versões de cada pacote sai das tags do repositório (`versions_by_package` em `backend/load/helpers.py`), não do changelog sozinho. A tag entra na lista quando o nome tem a forma `{id}/{versão}` e a versão começa com `v` seguida de números separados por ponto. Outro nome de tag fica de fora da lista. Ao abrir uma versão numerada, a API resolve a tag para o SHA e baixa a árvore daquele commit. O changelog dentro daquele commit é o que estava gravado na hora da publicação.

Consequência para a cópia: tag e commit viajam juntos. Um changelog com `version` preenchido e sem a tag correspondente aparece no histórico como versão que o seletor não oferece. Uma tag com o mesmo nome e outro SHA abre outra árvore com o mesmo número.

O contrato de pastas, changelog e tags está em [INICIALIZACAO/docs/HUMAN_guide/03-commits-tags-e-changelog.md](../INICIALIZACAO/docs/HUMAN_guide/03-commits-tags-e-changelog.md). A migração não edita esses arquivos. Ela copia as refs que já os contêm.

## Por que não basta copiar os arquivos

Cada versão antiga é um commit diferente. A tag `v0.1.00` aponta para o commit daquele dia. A tag `v0.2.00` aponta para um commit posterior. Os dois têm árvores diferentes.

Se alguém baixasse os JSON da ponta e fizesse um commit novo na homologação, esse commit teria outro SHA. As tags antigas não teriam para onde apontar, a menos que todas apontassem para esse único commit novo. Aí `v0.1.00` e `v0.2.00` abririam a mesma árvore, a de hoje.

O procedimento que preserva as versões é copiar os objetos Git e fazer as refs de homologação apontarem para os mesmos SHAs que em produção. Na primeira vez, se os repositórios nasceram separados, o histórico de homologação é substituído pelo de produção. Nas seguintes, entram os commits que a produção ganhou desde a última cópia.

A branch padrão de produção é linear, e a tag nasce no commit de publicação dessa branch. Levar o histórico inteiro dessa branch leva os commits de todas as versões. Um clone raso (`--depth 1`) traz só a ponta. As tags antigas ficariam sem objeto, e o GitHub recusaria essas refs. O clone deste procedimento é completo.

## O que a cópia faz com cada tag

Tags são nomes do repositório inteiro, não de uma branch. O seletor lista todas as que casam com o formato, mesmo que o commit não seja mais a ponta.

| Situação | O que fazer |
| --- | --- |
| A tag só existe em produção | Criar a mesma ref em homologação, no mesmo SHA. O commit já precisa estar lá. |
| Existe nos dois e o SHA é o mesmo | Deixar como está. |
| Existe nos dois e o SHA é diferente | Alguém publicou o mesmo número na homologação com outro conteúdo. A ref de homologação passa a ter o SHA de produção. |
| Só existe em homologação | Apagar. É publicação feita no ambiente de teste. Se ficar, o seletor oferece uma versão que a produção não tem. |

Trabalho de homologação que ainda não foi publicado não tem tag. Ele está só em commits da branch padrão de homologação. Quando essa branch passa a apontar para a ponta de produção, esse trabalho sai da tela. Ele continua recuperável pela branch de backup criada antes da troca, como está mais abaixo.

Um prefixo do tipo `homolog/` no nome da tag não guarda as duas linhas ao mesmo tempo: a tela ignora tag fora do formato `{id}/v…`.

O aplicativo, no uso diário, não apaga tag e não troca o SHA de uma tag existente. Quem faz isso é este procedimento, e só no repositório de homologação.

Também entra na cópia, porque está dentro dos commits, o arquivo `rules/_acessos.json`. Ele liga o número do time do GitHub ao id da equipe. As duas máquinas usam a mesma `GH_ORGANIZATION`, então o número do time tem o mesmo significado nos dois sites. Depois da cópia, quem pode editar cada equipe na homologação é quem a produção declara. Pastas, ids e nomes visíveis passam a ser os de produção. Não se renomeia pasta durante a migração: o id da pasta faz parte do nome da tag.

Branches que não são a padrão ficam de fora da troca, com uma exceção: a branch de backup, criada de propósito. Um pull request antigo aberto contra a branch padrão de homologação deixa de fazer sentido, porque a base mudou. Esse pedido deve ser fechado. Incorporá-lo de volta traria o catálogo de teste para cima da cópia nova.

## O que fica de fora

- O repositório do aplicativo, as branches `dev` e `main` desse repositório e as variáveis do EasyPanel.
- Issues, pull requests, wiki, Actions e rulesets. A cópia é de commits e refs, não da configuração do repositório no GitHub.
- A proteção da branch e das tags. Ela continua como estava. Este procedimento não afrouxa a proteção de produção.
- Qualquer ref de produção que não seja a branch padrão e as tags. A homologação não recebe branches de trabalho que existam só em produção.

Quem lê o repositório de homologação passa a ver o conteúdo de produção. Isso inclui o site de homologação e qualquer URL externa (por exemplo o link de source do zendt) que aponte para esse repositório. Quem lê o repositório de produção não muda.

## Permissões

No uso diário, o GitHub App da homologação pode avançar a branch padrão (fast-forward) e criar uma tag nova. Isso é o que a tela faz ao salvar e ao publicar. Esse direito não cobre este procedimento quando a homologação divergiu, nem quando uma tag precisa mudar de SHA ou ser apagada.

A pessoa que executa a migração precisa, no repositório de **homologação**:

- criar a branch de backup;
- atualizar a branch padrão, inclusive com force push quando as histórias divergiram;
- criar tags, atualizar tags já existentes e apagar tags.

No repositório de **produção** basta ler. Não é necessário, e não se pede, permissão de escrita.

Se um ruleset da homologação bloqueia force push, apagar refs ou push sem pull request, a conta usada não consegue cumprir a lista acima até entrar na lista de bypass desse ruleset, no modo que isenta a regra por completo. Pode haver mais de um ruleset: um na branch padrão e outro nas tags. A conta precisa estar isenta em cada um que bloqueie o passo correspondente.

Essa isenção é uma janela, não a configuração permanente:

1. Abra a janela só no repositório de regras de homologação, depois de parar o site de homologação e antes do primeiro `git push`.
2. Feche a janela, tirando a conta da lista de bypass, depois de conferir os SHAs e antes de ligar de novo o site.

O App permanece com o direito do dia a dia (avançar a branch e criar tag nova). Não se acrescenta force push permanente ao App: a tela não envia force, e uma chave do App com force poderia rebobinar a branch de teste fora deste procedimento.

Produção não ganha janela de bypass. Se um push para produção for necessário para "destravar" alguma coisa, o procedimento está no repositório errado e deve parar.

Enquanto a janela estiver aberta, a mesma conta consegue estragar a homologação com um push qualquer. Por isso a janela fica aberta só durante os comandos, e o remoto de produção está com a URL de push desligada no clone local.

## Ordem

```mermaid
flowchart TD
  painel[Ler SOURCE_REPO nos dois painéis]
  aviso[Avisar quem edita na homologação]
  parar[Parar o site de homologação]
  janela[Abrir a janela de bypass só na homologação]
  backup[Gravar backup da ponta e das tags de homologação]
  fetch[Buscar de novo a ponta de produção]
  refs[Apontar branch e tags de homologação para os SHAs de produção]
  conferir[Conferir SHAs e a ausência de push em produção]
  fechar[Fechar a janela de bypass]
  ligar[Ligar o site de homologação]
  tela[Conferir a tela]

  painel --> aviso --> parar --> janela --> backup --> fetch --> refs --> conferir --> fechar --> ligar --> tela
```

## Preparação

### Avisar as pessoas

Quem editou regras na homologação desde a última cópia vai perder esse trabalho na tela. O trabalho não é apagado do GitHub: a branch de backup segura aqueles commits. Avise antes de parar o site, com o horário em que a homologação deixa de gravar e a previsão de volta. Produção não para. Quem estiver no site oficial continua editando, e um commit que nascer em produção depois do snapshot desta migração entra só na próxima cópia.

### Parar o site de homologação

No EasyPanel da máquina de homologação, pare o app do site. É o serviço `web`, o mesmo que implanta a branch `dev` do repositório do aplicativo. Parar significa interromper o container. Não apague o app, não mude a branch acompanhada e não mude variáveis.

Pare só essa máquina. A máquina de produção, que acompanha a branch `main` do repositório do aplicativo, continua executando.

O container parado não grava no repositório de regras. Sem isso, uma pessoa pode salvar na tela no meio da troca de refs. A API tentaria então gravar em cima da ponta antiga; ao receber conflito, ela relê a ponta e pode reaplicar essa edição de teste em cima da cópia nova.

### Abrir o registro

Crie uma pasta fora dos dois repositórios Git, por exemplo em `$HOME/migracao-regras-AAAA-MM-DD`. Os arquivos abaixo vão para essa pasta. Não os commite. Não grave token, senha nem chave privada nela.

Anote também, à mão ou nesse registro:

- a URL de `SOURCE_REPO` lida no painel de produção;
- a URL de `SOURCE_REPO` lida no painel de homologação;
- o horário em que o site de homologação foi parado.

As duas URLs têm de ser diferentes. Se forem iguais, as duas máquinas apontam para o mesmo repositório de regras e esta cópia não tem destino separado. Pare e corrija o painel antes de qualquer push. Corrigir o painel não é passo deste arquivo: [CONFIGURACAO.md](CONFIGURACAO.md) descreve a variável.

Confira também `GH_ORGANIZATION` nos dois painéis. No desenho atual as duas máquinas usam a mesma organização. O arquivo `rules/_acessos.json` guarda o número do time do GitHub, e esse número pertence a uma organização. Se os painéis mostrarem organizações diferentes, pare: copiar o arquivo de acessos aplicaria números de time de uma organização no site da outra.

### Janela de bypass

Com o site de homologação já parado, inclua a sua conta na lista de bypass dos rulesets do repositório de regras de homologação que impeçam force push, exclusão de tag ou atualização direta da branch padrão. Não altere rulesets do repositório de produção nem do repositório do aplicativo.

Se não existir ruleset e a sua conta já puder fazer esses pushes, siga mesmo assim o resto do procedimento. A ausência de ruleset não autoriza enviar nada para produção.

## Execução

Use uma única sessão de terminal, bash ou zsh, do primeiro bloco até o último. As variáveis ficam nessa sessão. O computador precisa de `git` e de acesso de rede ao GitHub. A conta dessa sessão é a conta da janela de bypass. Se o zsh recusar `set -euo pipefail`, execute antes `setopt pipefail` e `set -eu`.

Não rode estes comandos de dentro do clone do aplicativo. Eles criam um clone nu temporário, sem pasta de trabalho, só com os objetos Git.

### 1. Fixar origem, destino e pasta de registro

Troque as duas URLs pelas que você leu nos painéis. O sufixo `.git` pode ficar.

```bash
set -euo pipefail

PROD_URL='https://github.com/ORG/regras_orcamentarias_splormg.git'
HOMOL_URL='https://github.com/ORG/regras-teste.git'
DATA=$(date +%Y%m%d)
REGISTRO="$HOME/migracao-regras-$DATA"
mkdir -p "$REGISTRO"

if [ "$PROD_URL" = "$HOMOL_URL" ]; then
  echo 'As duas URLs são iguais. Pare.' >&2
  exit 1
fi

slug() {
  local u="$1"
  u="${u%.git}"
  u="${u#https://github.com/}"
  u="${u#git@github.com:}"
  printf '%s\n' "$u"
}

PROD_SLUG=$(slug "$PROD_URL")
HOMOL_SLUG=$(slug "$HOMOL_URL")
printf 'origem (produção): %s\n' "$PROD_SLUG"
printf 'destino (homologação): %s\n' "$HOMOL_SLUG"
```

Confira as duas linhas impressas antes de continuar. A origem tem de ser o repositório cujo painel de produção está em `SOURCE_REPO`. O destino tem de ser o da homologação.

### 2. Clonar a produção por completo e buscar a homologação para outro espaço de nomes

O clone nu coloca a produção em `refs/heads/` e `refs/tags/`. A homologação é buscada para `refs/homolog/`, para os nomes não se misturarem no disco.

A URL de push do remoto `origin` é trocada de propósito. `git fetch origin` continua lendo a produção. `git push origin` falha, porque `DISABLED` não é um destino Git. Essa falha é a trava local: um comando colado no remoto errado não alcança a produção.

```bash
WORKDIR=$(mktemp -d)
printf 'clone temporário: %s\n' "$WORKDIR"
git clone --bare "$PROD_URL" "$WORKDIR/prod.git"
cd "$WORKDIR/prod.git"

git remote set-url --push origin DISABLED
git remote add homolog "$HOMOL_URL"
git config remote.homolog.tagOpt --no-tags

git fetch homolog \
  '+refs/heads/*:refs/homolog/heads/*' \
  '+refs/tags/*:refs/homolog/tags/*'
```

`tagOpt --no-tags` impede o Git de copiar, por conta própria, as tags da homologação para `refs/tags/` deste clone. Essa pasta já é a da produção. Sem essa configuração, uma tag com o mesmo nome nos dois repositórios ficaria com o SHA da homologação, e o push do passo 9 devolveria esse SHA para a homologação em vez do SHA de produção. O refspec explícito continua gravando as tags de homologação em `refs/homolog/tags/`, que é a fotografia usada para achar o que apagar.

Não use `--depth`. Não use `--single-branch`.

### 3. Descobrir a branch padrão de cada repositório

Quando o repositório tem commits, o GitHub anuncia para onde o HEAD simbólico aponta.

```bash
branch_padrao() {
  git ls-remote --symref "$1" HEAD | awk '/^ref:/ { sub("refs/heads/", "", $2); print $2 }'
}

PROD_BRANCH=$(branch_padrao origin)
HOMOL_BRANCH=$(branch_padrao homolog)
printf 'branch padrão da produção: %s\n' "$PROD_BRANCH"
printf 'branch padrão da homologação: %s\n' "$HOMOL_BRANCH"
```

Se `HOMOL_BRANCH` vier vazio, a homologação ainda não tem commits. Nesse caso a branch padrão é a que o GitHub mostra na página do repositório, em geral `main`. Exporte-a à mão (`export HOMOL_BRANCH=main`) só depois de olhar essa página. Não invente o nome.

Se os dois nomes diferirem, a cópia mesmo assim aponta a branch padrão de homologação para o commit da branch padrão de produção. Não renomeie branch nenhuma neste procedimento. O aplicativo de cada ambiente pergunta o nome ao seu próprio repositório.

### 4. Confirmar que o clone é o repositório de regras

```bash
if git cat-file -e "refs/heads/${PROD_BRANCH}:backend/main.py" 2>/dev/null; then
  echo 'Este clone é o repositório do aplicativo. Pare.' >&2
  exit 1
fi

git cat-file -e "refs/heads/${PROD_BRANCH}:rules/_meta.json"
echo 'rules/_meta.json encontrado na produção.'
```

O bloco termina imprimindo `rules/_meta.json encontrado na produção.` Se `git cat-file` falhar, a origem não é um repositório de regras. Pare. Trocar `SOURCE_REPO` fica fora deste procedimento.

### 5. Fotografar os dois repositórios antes de alterar qualquer ref

```bash
{
  echo "data=$DATA"
  echo "prod=$PROD_SLUG branch=$PROD_BRANCH"
  echo "homolog=$HOMOL_SLUG branch=$HOMOL_BRANCH"
  echo
  echo '## produção refs/heads e refs/tags'
  git ls-remote --refs origin 'refs/heads/*' 'refs/tags/*'
  echo
  echo '## homologação refs/heads e refs/tags'
  git ls-remote --refs homolog 'refs/heads/*' 'refs/tags/*'
} | tee "$REGISTRO/antes.txt"

git ls-remote origin "refs/heads/${PROD_BRANCH}" | awk '{print $1}' > "$REGISTRO/prod-sha-antes.txt"
```

```bash
git ls-remote --refs homolog 'refs/heads/*' 'refs/tags/*' > "$REGISTRO/homolog-refs-antes.txt"
```

Esse arquivo é a lista crua que o desfazer reaplica. Uma segunda execução no mesmo dia, com o mesmo `$REGISTRO`, apagaria essa fotografia. Se for preciso rodar de novo no mesmo dia, use outro diretório de registro.

### 6. Criar a branch de backup na homologação

Pule este passo só se a homologação não tinha a branch padrão (nenhuma ref em `refs/homolog/heads/`).

A branch `arquivo/pre-migracao-AAAA-MM-DD` é criada no repositório de homologação, apontando para a ponta que a homologação tem agora. O aplicativo não lê esse nome: ele só lê a branch padrão. A branch de backup não entra em produção.

```bash
if git show-ref --verify --quiet "refs/homolog/heads/${HOMOL_BRANCH}"; then
  git push homolog \
    "refs/homolog/heads/${HOMOL_BRANCH}:refs/heads/arquivo/pre-migracao-${DATA}"
else
  echo 'Homologação sem branch padrão. Sem backup de branch.'
fi
```

Se o GitHub recusar a criação, o ruleset está bloqueando branches novas. Inclua essa regra na janela de bypass e repita só este push. Não apague `main` para "liberar".

Em seguida, procure tags de homologação cujo commit não está nessa branch. No desenho atual do aplicativo isso não acontece: a tag nasce num commit da branch padrão, e a história é linear. Se o comando abaixo imprimir alguma ref, ele também empurra o commit para uma branch extra de backup, com um sufixo numérico para cada tag. Sem isso, o desfazer perderia um commit que a branch de backup principal não alcança. Anote no registro cada nome impresso.

```bash
if git show-ref --verify --quiet "refs/homolog/heads/${HOMOL_BRANCH}"; then
  n=0
  while read -r ref; do
    [ -n "$ref" ] || continue
    if git merge-base --is-ancestor "${ref}^{commit}" "refs/homolog/heads/${HOMOL_BRANCH}"; then
      continue
    fi
    n=$((n + 1))
    sha=$(git rev-parse "${ref}^{commit}")
    extra="arquivo/pre-migracao-${DATA}-extra-${n}"
    echo "tag fora da branch padrão: $ref -> refs/heads/${extra} ($sha)"
    git push homolog "${sha}:refs/heads/${extra}"
  done < <(git for-each-ref --format='%(refname)' refs/homolog/tags)
fi
```

As tags leves que o aplicativo cria têm o commit na própria ref. O sufixo `^{commit}` acompanha também uma tag anotada, se alguém tiver criado uma à mão. O laço lê a lista pelo redirecionamento `< <(...)`, não por um pipe, para um `git push` recusado interromper a sessão em vez de seguir no processo pai.

### 7. Buscar a produção de novo, imediatamente antes de atualizar a homologação

O site oficial continuou no ar. Este fetch apanha commits gravados em produção enquanto o backup era preparado. O snapshot da migração é a ponta que este comando trouxer, não a ponta de alguns minutos atrás.

```bash
git fetch origin \
  '+refs/heads/*:refs/heads/*' \
  '+refs/tags/*:refs/tags/*'

git rev-parse "refs/heads/${PROD_BRANCH}" | tee "$REGISTRO/prod-sha-snapshot.txt"
```

### 8. Apontar a branch padrão de homologação para esse snapshot

Se a ponta antiga de homologação já for ancestral da ponta de produção, o push é um fast-forward e vai sem force. Se a homologação tiver commits que a produção não tem, o push leva `+`, que é o force. Nos dois casos o resultado é o mesmo SHA dos dois lados.

```bash
destino_push=$(git remote get-url --push homolog)
case "$destino_push" in
  *"$PROD_SLUG"*)
    echo 'O push de homologação aponta para a produção. Pare.' >&2
    exit 1
    ;;
esac

if ! git show-ref --verify --quiet "refs/homolog/heads/${HOMOL_BRANCH}"; then
  git push homolog "refs/heads/${PROD_BRANCH}:refs/heads/${HOMOL_BRANCH}"
elif git merge-base --is-ancestor \
    "refs/homolog/heads/${HOMOL_BRANCH}" \
    "refs/heads/${PROD_BRANCH}"; then
  git push homolog "refs/heads/${PROD_BRANCH}:refs/heads/${HOMOL_BRANCH}"
else
  git push homolog "+refs/heads/${PROD_BRANCH}:refs/heads/${HOMOL_BRANCH}"
fi
```

O `case` é uma segunda trava: se o slug de produção aparecer na URL de push do remoto `homolog`, o comando não envia.

Se o GitHub recusar por proteção de branch ou por force push bloqueado, não troque o `+` por outro remoto. Volte à janela de bypass da homologação, confirme que a conta está isenta naquele ruleset, e repita este passo.

### 9. Igualar as tags

O primeiro push cria as tags que faltam e move as que existem nos dois lados com SHA diferente. Ele não apaga tag que só existe na homologação. O laço seguinte apaga essas.

Os nomes têm barra (`16a2d704637f9617/v0.1.00`). As refs vão entre aspas para o shell não quebrá-las.

```bash
git push homolog '+refs/tags/*:refs/tags/*'

while read -r ref; do
  [ -n "$ref" ] || continue
  nome=${ref#refs/homolog/tags/}
  if git show-ref --verify --quiet "refs/tags/${nome}"; then
    continue
  fi
  git push homolog --delete "refs/tags/${nome}"
done < <(git for-each-ref --format='%(refname)' refs/homolog/tags)
```

`refs/homolog/tags/` ainda é a fotografia do passo 2. `refs/tags/` é a produção, atualizada no passo 7. Por isso o laço apaga, na homologação, o nome que a produção não tem, mesmo que o passo 9 já tenha movido as tags em comum.

Se a homologação não tinha tags, o laço não imprime nada e não apaga nada. O push das tags de produção basta.

Não use `git tag -f` nem `git push --tags` como atalho. `--tags` não atualiza tag que mudou de SHA e não apaga as que sobram.

### 10. Conferir os identificadores

A branch padrão dos dois repositórios de regras fica com o mesmo SHA: o valor gravado em `prod-sha-snapshot.txt`. A lista de tags, nome e SHA, fica igual. `diff` sem saída é o resultado esperado.

```bash
SNAP=$(cat "$REGISTRO/prod-sha-snapshot.txt")
HOMOL_SHA=$(git ls-remote homolog "refs/heads/${HOMOL_BRANCH}" | awk '{print $1}')
printf 'snapshot produção: %s\n' "$SNAP"
printf 'homologação agora: %s\n' "$HOMOL_SHA"
if [ "$SNAP" != "$HOMOL_SHA" ]; then
  echo 'A branch de homologação não ficou no snapshot. Pare e não ligue o site.' >&2
  exit 1
fi

git ls-remote --refs origin 'refs/tags/*' | sort > "$REGISTRO/prod-tags.txt"
git ls-remote --refs homolog 'refs/tags/*' | sort > "$REGISTRO/homolog-tags.txt"
if ! diff -u "$REGISTRO/prod-tags.txt" "$REGISTRO/homolog-tags.txt"; then
  echo 'As tags diferem. Pare e não ligue o site.' >&2
  exit 1
fi
echo 'Tags iguais.'
```

Confira também que a produção não foi movida por este clone. O SHA atual da produção pode ser o da fotografia inicial, o do snapshot, ou um SHA mais novo se o site oficial gravou depois do fetch final. Este clone não cria commit, então um SHA novo em produção nesse intervalo saiu do site oficial, não daqui.

```bash
git ls-remote origin "refs/heads/${PROD_BRANCH}" | awk '{print $1}' > "$REGISTRO/prod-sha-depois.txt"
echo 'produção antes:' "$(cat "$REGISTRO/prod-sha-antes.txt")"
echo 'produção snapshot:' "$SNAP"
echo 'produção agora:' "$(cat "$REGISTRO/prod-sha-depois.txt")"
```

Se "produção agora" for diferente do snapshot, o site oficial gravou de novo depois do fetch. Não persiga esse commit nesta mesma execução. Anote os três SHAs no registro. A homologação fica no snapshot. O commit posterior continua só na produção até a próxima migração.

Confirme a trava antes de qualquer tentativa de push para a origem. Se a URL de push não for exatamente `DISABLED`, pare. Não "teste" um push contra a URL real de produção.

```bash
push_origin=$(git remote get-url --push origin)
if [ "$push_origin" != "DISABLED" ]; then
  echo 'A URL de push da origem não está travada. Pare.' >&2
  exit 1
fi
if git push origin "refs/heads/${PROD_BRANCH}"; then
  echo 'O push para origem foi aceito. Pare e revise os remotos.' >&2
  exit 1
fi
echo 'Push para a origem recusado, como previsto.'
```

A branch `arquivo/pre-migracao-…` continua na homologação. Não a apague neste momento.

## Fechar a janela e ligar o site

1. Tire a sua conta da lista de bypass de todos os rulesets do repositório de regras de homologação em que ela foi incluída. Confira na página de cada ruleset que a conta não está mais na lista. O App do ambiente continua na lista do dia a dia.
2. No EasyPanel da máquina de homologação, inicie de novo o app do site. Não altere branch nem variáveis. `SOURCE_REPO` continua sendo o repositório de homologação.
3. Espere o container ficar de pé. A primeira abertura autenticada baixa a árvore inteira do GitHub e pode demorar mais que as seguintes.

O processo novo monta o catálogo do zero. Isso importa porque um processo que tivesse continuado no ar só recarrega sozinho quando o SHA da branch padrão muda: `_sincronizar_head_externo` em `backend/main.py` compara a ponta a cada 15 segundos (`_HEAD_POLL_SECONDS`) e, se mudou, chama `_reload_from_github`, que limpa o cache de tags. Se a ponta fosse a mesma e só as tags tivessem mudado, esse ciclo não apagaria tags velhas da memória (`refresh_new_tags` só acrescenta). Parar e ligar cobre os dois casos. Não se depende do ciclo de 15 segundos para dar a migração por encerrada.

Na tela de homologação, com uma conta da organização:

- a versão `atual` lista as mesmas equipes e os mesmos pacotes que a produção;
- um pacote aberto na versão `atual` mostra as mesmas regras;
- o seletor de versões mostra os mesmos números que a produção, e uma versão antiga abre o conteúdo daquela tag;
- uma linha de changelog sem `version` em produção aparece em homologação como "Aguardando release".

Uma edição feita agora na homologação é um commit novo em cima do snapshot. A homologação deixa de ser idêntica à produção a partir desse commit. É o uso normal do ambiente de teste. Anote o SHA se quiser provar que a gravação voltou. Não faça essa edição no repositório de produção.

O clone temporário em `$WORKDIR` pode ser apagado depois da conferência (`rm -rf "$WORKDIR"`). A pasta `$REGISTRO` fica.

## Desfazer

Desfazer restaura a homologação como ela estava na fotografia, não "mescla" o backup de volta. Vale a pena enquanto a branch de backup e o arquivo `antes.txt` ainda existem. Commits gravados na homologação depois da migração saem da branch padrão ao desfazer. Avise de novo e pare o site de homologação antes.

Reabra a janela de bypass só na homologação. Pare o site de homologação de novo.

Os comandos escrevem só no remoto `homolog`. Preencha `REGISTRO` com a pasta da migração que será desfeita, não com uma pasta nova: o passo 1, se rodado de novo, calcularia a data de hoje e poderia apontar para outro diretório. Não rode o passo 5 de novo. Ele regrava `homolog-refs-antes.txt` e apaga a fotografia.

Se o clone temporário ainda existe, entre nele (`cd "$WORKDIR/prod.git"`) e confira os remotos. Se ele já foi apagado, repita apenas o clone, o travamento do push de `origin` e o `git remote add homolog` dos passos 1 e 2. Em seguida busque as branches da homologação, para o disco local receber os commits antigos que a branch de backup ainda aponta. Um clone novo da produção não contém esses commits até esse fetch.

```bash
set -euo pipefail
REGISTRO="$HOME/migracao-regras-AAAAMMDD"
HOMOL_BRANCH='main'
PROD_SLUG='ORG/regras_orcamentarias_splormg'

if [ ! -s "$REGISTRO/homolog-refs-antes.txt" ]; then
  echo 'Fotografia vazia ou ausente. Pare. Não apague tags.' >&2
  exit 1
fi

push_homolog=$(git remote get-url --push homolog)
case "$push_homolog" in
  *"$PROD_SLUG"*)
    echo 'O remoto de homologação aponta para a produção. Pare.' >&2
    exit 1
    ;;
esac
if [ "$(git remote get-url --push origin)" != "DISABLED" ]; then
  echo 'A URL de push da origem não está travada. Pare.' >&2
  exit 1
fi

git config remote.homolog.tagOpt --no-tags
git fetch homolog '+refs/heads/*:refs/homolog/heads/*'
git ls-remote homolog 'refs/heads/arquivo/pre-migracao-*'

while read -r sha ref; do
  [ -n "${sha:-}" ] || continue
  if [ "$ref" = "refs/heads/${HOMOL_BRANCH}" ] || [[ "$ref" == refs/tags/* ]]; then
    git push homolog "+${sha}:${ref}"
  fi
done < "$REGISTRO/homolog-refs-antes.txt"

while read -r sha ref; do
  [ -n "${ref:-}" ] || continue
  [[ "$ref" == refs/tags/* ]] || continue
  if awk '{print $2}' "$REGISTRO/homolog-refs-antes.txt" | grep -Fx -- "$ref" >/dev/null; then
    continue
  fi
  git push homolog --delete "$ref"
done < <(git ls-remote --refs homolog 'refs/tags/*')
```

Troque `AAAAMMDD`, o nome da branch e `PROD_SLUG` pelos valores anotados em `antes.txt`. O `git ls-remote` das branches `arquivo/pre-migracao-*` tem de listar o backup antes dos pushes. Se não listar nada, pare: sem essa branch os commits antigos podem não estar mais alcançáveis, e o laço seguinte não deve mover a branch padrão.

O `ls-remote` de uma fotografia vazia interrompe o script antes de qualquer push. Isso cobre o primeiro enchimento de um repositório que não tinha commits: este desfazer não apaga sozinho a branch criada naquela execução.

O primeiro laço devolve a branch padrão e cada tag ao SHA fotografado. Outras branches, inclusive `arquivo/pre-migracao-…`, ficam como estão. O segundo laço apaga tag que exista agora na homologação e não esteja na fotografia. A comparação do nome é a linha inteira (`grep -Fx`), para `v0.1.00` não ser confundido com `v0.1.001`.

Uma tag leve, que é o que o aplicativo cria, aponta para o commit. A branch de backup alcança esse commit, e o fetch acima o traz para o clone. Uma tag anotada criada à mão tem um objeto próprio; a branch de backup não guarda esse objeto. Se o push de uma tag assim for recusado porque o objeto não existe mais, pare. Não continue apagando as outras.

Confira em seguida. Os dois lados são ordenados, e a comparação usa só a branch padrão e as tags. Branches de backup ficam de fora dos dois lados.

```bash
awk -v branch="refs/heads/${HOMOL_BRANCH}" '
  $2 == branch || index($2, "refs/tags/") == 1 { print }
' "$REGISTRO/homolog-refs-antes.txt" | sort > "$REGISTRO/esperado.txt"

git ls-remote --refs homolog "refs/heads/${HOMOL_BRANCH}" 'refs/tags/*' \
  | sort > "$REGISTRO/agora-ordenado.txt"

if ! diff -u "$REGISTRO/esperado.txt" "$REGISTRO/agora-ordenado.txt"; then
  echo 'A homologação não voltou à fotografia. O site continua parado.' >&2
  exit 1
fi
echo 'Branch padrão e tags voltaram à fotografia.'
```

Saída `Branch padrão e tags voltaram à fotografia.` encerra o desfazer no Git. Feche a janela de bypass e ligue o site de homologação.

Não faça esse desfazer no repositório de produção. Não recupere um experimento incorporando a branch de backup com merge: o merge soma os dois catálogos no mesmo histórico e estraga os SHAs que as tags de produção nomeiam. Se, no futuro, uma regra específica do backup precisar voltar à tela de teste, isso é uma edição nova, feita pela tela ou por um commit novo em cima da ponta já migrada, e a próxima migração vai descartá-la de novo.

## Erros que interrompem o procedimento

**O clone tem `backend/main.py`.** A origem foi o repositório do aplicativo. Apague o diretório temporário e recomece a partir das URLs dos painéis. Não empurre esse clone para lugar nenhum.

**As duas `SOURCE_REPO` são iguais.** Não há para onde copiar sem escrever em produção. Nada deve ser enviado. Ajuste os painéis para repositórios de regras distintos e só então volte a este arquivo.

**O GitHub recusou o push para a homologação.** A janela de bypass não cobre o ruleset que bloqueou. Leia a mensagem: force push, tag existente, exclusão e pull request obrigatório são regras diferentes. Ajuste a janela da homologação e repita o passo recusado. Os passos anteriores, se o push deles foi aceito, não precisam ser desfeitos para tentar de novo.

**O `diff` das tags mostrou diferença.** Não ligue o site. Se o push das tags foi parcial, repita o passo 9. Se uma tag de produção não entrou porque o objeto não existe no destino, o clone foi raso ou o fetch final não rodou. Busque a produção de novo, sem `--depth`, e repita os passos 8 e 9.

**Alguém publicou na homologação no meio do caminho.** O site não estava parado. Pare o site, busque a homologação de novo para `refs/homolog/`, recrie o backup com outra data se a ponta mudou, e refaça a partir do passo 7. O backup antigo fica. Não o use como origem da cópia: a origem é sempre a produção.

**A tentação de commitar um ajuste.** Um arquivo que "parece errado" na homologação depois da cópia está igual à produção, porque é o mesmo SHA. Corrigir na homologação cria uma história nova e faz a próxima comparação de SHA falhar. Correção de conteúdo de regra é edição no site de produção, ou uma edição consciente de teste, nunca um passo da migração.

**`git push --mirror`.** Além da branch e das tags, um espelho tenta copiar toda ref, inclusive refs de pull request, e apaga no destino o que não existe na origem, inclusive a branch de backup se ela tiver sido criada antes. Este procedimento não o usa.

## Da próxima vez

Cada migração é uma execução nova deste arquivo, com uma data nova no backup e no registro. Backups antigos podem permanecer na homologação: eles não aparecem na tela. Não os envie para produção.

Entre uma migração e a seguinte, a homologação diverge de novo assim que alguém salva ou publica no site de teste. Tags criadas só lá serão apagadas na próxima execução. Tags de produção novas serão criadas. Números iguais com SHAs diferentes serão realinhados para o SHA de produção.

A produção não é refresco da homologação. Nada neste arquivo copia homologação para produção.
