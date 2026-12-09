### Descrição

Inicialmente, o sistema foi projetado para incluir a funcionalidade de "inativar" regras em vez de excluí-las permanentemente. O objetivo era permitir que, caso fosse necessário reutilizar uma regra, bastasse acioná-la novamente por meio de uma opção de reativação, evitando a necessidade de recriá-la do zero.

No entanto, a ferramenta responsável pela execução das regras (o pacote `zendt`, utilizado em ambientes R e Python) não diferencia regras ativas de inativas. Essa limitação decorre do fato de o pacote ter sido concebido como uma biblioteca genérica; incorporar esse controle de estado o tornaria excessivamente acoplado ao contexto específico desta aplicação, fugindo ao propósito do projeto.

Na prática, essa divergência compromete a consistência entre as ferramentas: mesmo que uma regra fosse marcada como inativa na interface da aplicação, ela permaneceria disponível para execução via funções em Python ou R (sendo processada normalmente caso invocada), além de continuar sendo exibida pela função de listagem de regras do pacote.

### Solução

* **Objetivo:** Garantir a integridade lógica e a consistência de estado entre a interface da aplicação e o motor de execução das regras (`zendt`).
* **Ação:** Alterar o comportamento da aplicação para que a remoção de uma regra resulte em sua exclusão definitiva (remoção física do arquivo `.json`).

Dessa forma, ao excluir uma regra na interface, será realizado um *commit* removendo o respectivo arquivo `.json` do repositório. Consequentemente, as funcionalidades de visualização e reativação de regras inativas serão descontinuadas na aplicação.

Caso seja necessário restaurar uma regra excluída utilizando apenas a interface do sistema, o seguinte procedimento deverá ser adotado:

1. Selecionar, no histórico de versões da aplicação, a última versão em que a regra ainda estava presente para visualizá-la;
2. Acessar a regra e realizar o *download* de seu arquivo `.json` diretamente pela aplicação;
3. Retornar à tela principal, selecionar a opção **"Criar nova regra"** e realizar o *upload* do arquivo `.json` baixado.

### Descrição da Implementação

O botão **Excluir** fica no cartão da regra, na versão atual (aguardando release) de um pacote ativo, dentro de uma equipe ativa. Quem exclui é membro da equipe ou administrador. O diálogo pede o motivo, de preenchimento obrigatório. Não há interruptor de regras inativas nem ação de reativar.

O pedido vai para `POST .../{versão}/rule/delete`, com o nome da regra e o motivo. Só a versão atual aceita o pedido. A operação corre na mesma trava de escrita dos outros commits.

Antes de gravar, o app percorre os `.json` do pacote, fora `_meta.json` e `changelog.json`, e procura `decisionNode` cujo `content.key` é o nome da regra. O arquivo da própria regra fica de fora: um nó que aponta para ela mesma não impede a exclusão. A varredura não sai do pacote. Se outra regra ainda chama, nada é gravado. A resposta é 409 e o diálogo permanece aberto com o texto:

```
AÇÃO NÃO PERMITIDA: Não é possível excluir a regra {nome}. Essa regra é referenciada por outras regras (via decision nodes) e excluí-la pode causar inconsistências.
Para excluir esta regra, altere ou exclua as demais regras que a chamam: alfa, beta
```

No diálogo, o texto inteiro aparece em vermelho escuro e **AÇÃO NÃO PERMITIDA** fica em negrito. Os nomes de quem chama seguem no mesmo texto, em sequência e em ordem alfabética.

A lista vem em ordem alfabética. A pessoa altera o `key` nessas regras, ou as exclui depois de deixarem de chamar, e repete a exclusão.

Se ninguém mais chama, o commit apaga `{nome}.json`. Se a regra tinha etiqueta, a chave sai de `etiqueta_regra` no mesmo commit; `etiqueta_cor` permanece. O `_meta.json` do pacote guarda só essas duas chaves: a lista `inativo` não é mais lida nem gravada. O histórico recebe uma entrada `Exclusão de Regra`, com alvo no nome da regra e a descrição igual ao motivo informado. A versão sobe um minor e a tag nova é `{id do pacote}/{versão nova}`. As tags já publicadas não são reescritas, então uma versão antiga continua com o arquivo. A mensagem do commit é `Excluir regra {id da equipe}/{id do pacote}/{nome}`.

A lista de regras é o conjunto de arquivos `.json` do pacote. Equipe e pacote seguem com desativação por `status` nos seus próprios `_meta.json`.
