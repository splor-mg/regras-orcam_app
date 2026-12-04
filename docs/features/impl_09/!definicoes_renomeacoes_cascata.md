# Renomeação de regra e cascata dos decision nodes

O nome da regra é o arquivo. O caminho é `rules/{id da equipe}/{id do pacote}/{nome}.json`. A ferramenta que aplica as regras em outros projetos lê esse nome de arquivo, então a regra não ganhou um id estável como a equipe e o pacote. Renomear move o arquivo. A cascata existe para o `key` do `decisionNode`, que guarda esse mesmo nome.

Há dois tratamentos, os dois no app, dentro da trava de escrita, lendo só o pacote da regra:

- Renomear troca, no mesmo commit, todo `decisionNode.content.key` daquele pacote que era o nome antigo.
- Excluir (desativar) é recusado enquanto outra regra do pacote ainda aponta para ela. A pessoa ajusta ou exclui essas regras e tenta de novo.

O nome de uma coluna de saída, e o uso desse nome dentro de uma expressão, não entra nessa cascata.

## Onde a pessoa renomeia

O ícone fica na página aberta pelo lápis do card, ao lado do nome da regra. O card do pacote não tem mais essa ação. A visualização da regra, a criação de uma regra nova e uma versão já publicada também não.

O diálogo pede o nome novo. Se a gravação dá certo, o endereço da página é trocado pelo nome novo, ainda em edição, e o grafo é carregado de novo a partir do arquivo que foi movido. O que estava só na tela, sem ter sido salvo, não vai no pedido de renomeação.

## Quem pode, e em qual versão

Só na versão atual do pacote. A equipe precisa estar ativa, e a pessoa precisa ser membro dela ou administradora. O pacote também precisa estar ativo. A própria regra precisa estar ativa: uma regra inativa não é renomeada, e a resposta pede para reativá-la antes.

O nome novo aceita letras, números, hífen e sublinhado, começando por letra ou número, sem barra, sem ponto. `_meta` e `changelog` são recusados. O nome não pode repetir o de outra regra do mesmo pacote. A comparação do nome e a do `key` são exatas: `Impostos` e `impostos` são nomes diferentes.

## Como a varredura acha quem chama

A árvore do repositório já está na memória do processo. A varredura não pede a árvore de novo. Ela percorre os blobs `*.json` de `rules/{id da equipe}/{id do pacote}/`, fora `_meta.json` e `changelog.json`.

Para cada arquivo cujo conteúdo ainda não está no cache, o app baixa o blob. Os downloads andam de oito em oito. O cache guarda o JSON pelo SHA por trinta minutos, até quinhentos blobs. Um SHA já lido, por uma abertura de editor ou por uma varredura anterior, não volta ao GitHub.

Em cada JSON, a busca olha a lista `nodes`. Entra um nó cujo `type` é `decisionNode` e cujo `content` é um objeto. A referência é `content.key`, comparada ao nome da regra. `key` vazio não conta. Nó aninhado fora dessa lista não entra.

A varredura não sai do pacote. O editor só oferece, nesse `key`, regras do mesmo pacote. Uma chamada que apontasse para uma regra de outro pacote não seria atualizada nem bloquearia a exclusão.

Tudo isso ocorre com a trava de escrita ocupada, a mesma que serializa os outros commits. Se a rede ou o GitHub falha no meio da leitura, a operação aborta e nenhum arquivo é publicado.

## Renomear: um commit com a troca dos keys

Depois da validação, o app baixa os JSON do pacote e copia em memória cada um que tenha pelo menos um `decisionNode` com `key` igual ao nome antigo. Em todos esses nós, o `key` passa a ser o nome novo. Os demais campos do nó ficam como estavam. Um JSON que não cita o nome antigo não entra no commit.

O arquivo da regra vai para o caminho novo:

- Se o próprio JSON dela citava o nome antigo, o commit grava o texto já com o `key` novo nesse caminho.
- Se não citava, o caminho novo aponta para o blob que já existia. O texto não é enviado de novo. Um arquivo grande pesa só quando o conteúdo precisa mudar.

O caminho antigo é apagado no mesmo commit. Se a regra tinha etiqueta, a chave em `etiqueta_regra` do `_meta.json` do pacote acompanha o nome novo. `etiqueta_cor` e a lista `inativo` não mudam.

O histórico ganha uma entrada, tipo `Alteração de Nome`, com alvo no nome novo e a descrição `Alteração nome da regra de {antigo} para {novo}`. Não há uma linha por regra que teve o `key` trocado. A versão do pacote sobe um patch (`vX.Y.ZZ`, o último número). A tag publicada é `{id do pacote}/{versão nova}`. As tags já existentes não são reescritas, e uma versão antiga continua com os nomes e os `key` da época.

A mensagem do commit é `Renomear regra {id da equipe}/{id do pacote}/{nome antigo} para {nome novo}`.

## Excluir: bloqueio, sem reescrever as chamadas

Na interface, excluir uma regra é desativá-la: o arquivo permanece e o nome entra na lista `inativo` do `_meta.json` do pacote. O histórico registra `Exclusão de Regra` e a versão sobe um minor.

Antes disso, a mesma varredura procura quem chama. O arquivo da própria regra fica de fora, então um `decisionNode` que aponta para ela mesma não impede a exclusão. Qualquer outra regra do pacote que tenha `content.key` igual ao nome bloqueia a operação, esteja essa regra ativa ou inativa.

Nada é gravado. A resposta é 409, e o diálogo de confirmação permanece aberto com o texto:

```
Não é possível excluir a regra {nome}. Essa regra é referenciada por outras regras (via decision nodes) e excluí-la pode causar inconsistências.
Para excluir esta regra, altere ou exclua as demais regras que a chamam:
- alfa
- beta (inativa)
```

A lista vem em ordem alfabética. Regra inativa aparece com `(inativa)`. A pessoa altera o `key` nessas regras, ou as desativa depois de deixarem de chamar, e repete a exclusão. Se ninguém mais chama, a desativação segue.

Reativar uma regra não varre decision nodes.

## O que fica de fora

Não há um índice de dependências no `_meta.json`. A lista de quem chama é lida dos JSON na hora. Salvar uma regra, criar uma regra ou editar um `decisionNode` sem ser renomeação ou exclusão não percorre o pacote.

Não há reescrita de coluna de saída. Se a regra A produz o campo `impostos` e a regra X usa esse nome num `field` ou numa expressão, trocar o nome da coluna em A deixa X como está.

Uma versão já publicada não é atualizada. O commit novo vale para a ponta do pacote e para a tag patch ou minor criada nessa operação.
