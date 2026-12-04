# Identificador estável de equipe e pacote

Equipe e pacote passam a ter um id fixo. O nome que a pessoa vê fica no metadado. Renomear grava esse campo e não move pasta, tag nem acesso.

A regra continua com o nome no arquivo. Renomear regra segue publicando um patch e, quando outra regra do mesmo pacote a cita num `decisionNode`, atualizando essa chave. Isso não mudou.

## Como funcionava

O nome visível era a identidade no Git e na aplicação.

O nome da equipe era a pasta `rules/{equipe}/` e a chave dela em `rules/_meta.json`. O objeto tinha `descricao` e `status`. O nome do pacote era a pasta `rules/{equipe}/{pacote}/` e a chave dele no `_meta.json` da equipe. A tag de versão era `{pacote}/vX.Y.ZZ`, com o nome do pacote e sem a equipe. Por isso o nome do pacote tinha de ser único no repositório inteiro.

`rules/_acessos.json` guardava o nome da equipe. A chave do arquivo é o id numérico do time no GitHub. O valor era a lista de nomes de equipe do catálogo que aquele time podia editar. A sessão do usuário carregava esses nomes, e a tela usava o mesmo texto na URL, na permissão e no título.

Renomear uma equipe, num único commit:

- reescrevia `rules/_meta.json`, trocando a chave e guardando o nome deixado em `nomes_anteriores`
- movia cada arquivo de `rules/{nome antigo}/` para `rules/{nome novo}/`, apontando o caminho novo para o blob que já existia e apagando o caminho antigo
- reescrevia `rules/_acessos.json` para o acesso acompanhar o nome novo

Renomear um pacote fazia o mesmo na pasta daquele pacote e na chave do `_meta.json` da equipe. A descrição, sozinha, só alterava o metadado.

O pedido ao GitHub crescia com a quantidade de arquivos. Cada arquivo virava duas entradas na árvore, sem o texto do JSON. Uma equipe com milhares de regras podia deixar esse `POST` grande o bastante para demorar ou ser recusado. Se a pasta e a chave do metadado ficassem diferentes, o catálogo inteiro deixava de carregar, inclusive o login.

Os nomes antigos ficavam reservados. Outra equipe ou outro pacote não podia adotá-los. O próprio item podia voltar a um nome que já foi dele: esse nome saía da lista e o nome deixado entrava no lugar.

A lista de versões juntava a tag do nome atual com as tags dos nomes guardados. Abrir uma versão publicada procurava `{nome atual}/vX.Y.ZZ` e, se não achasse, `{nome antigo}/vX.Y.ZZ`. Na árvore daquele commit, a pasta era procurada com o nome da equipe e do pacote da época. A tag antiga não era reescrita.

Quem renomeava a equipe via o nome novo na própria sessão. As outras sessões continuavam com o nome antigo até um novo login, porque a permissão e a URL usavam esse texto.

Nome de equipe e de pacote aceitava letras, números, ponto, hífen e sublinhado, sem barra. Não podia ser `_meta`, `changelog` nem, na equipe, `_acessos`. A descrição continuava com no máximo 300 caracteres. Só item ativo podia ser editado. Equipe, só o administrador. Pacote, quem é membro de uma equipe ativa.

Equipe e pacote não publicavam versão. O commit era só o da renomeação ou da descrição.

## Como passou a funcionar

O id é a identidade. O nome é um rótulo.

Ao criar uma equipe, o app gera um id de 16 caracteres hexadecimais, único entre as chaves de `rules/_meta.json`. A pasta nasce como `rules/{id}/`, com um `_meta.json` vazio para os pacotes. A pessoa informa nome e descrição, e esses campos entram no objeto daquela chave, junto com `status`:

```json
{
  "a1b2c3d4e5f67890": {
    "nome": "DCAF",
    "descricao": "Diretoria Central de Análise Fiscal",
    "status": "ativo"
  }
}
```

Ao criar um pacote, o app gera outro id, único entre os pacotes do repositório, porque a tag não traz a equipe. A pasta é `rules/{id da equipe}/{id do pacote}/`. O nome e a descrição ficam na chave desse id no `_meta.json` da equipe. A tag de uma versão publicada é `{id do pacote}/vX.Y.ZZ`. Exemplo: o pacote de nome "relatorios" com id `aa1234567890abcd` publica `aa1234567890abcd/v1.0.00`.

O catálogo lê as equipes pelas chaves de `rules/_meta.json` e os pacotes pelas chaves de `rules/{id da equipe}/_meta.json`. Uma pasta sem chave correspondente não entra na lista e não impede o carregamento.

Renomear uma equipe localiza o objeto pelo id e grava o campo `nome`. Se só a descrição mudou, grava `descricao`. O commit reescreve `rules/_meta.json`. A pasta, os pacotes, as regras e `rules/_acessos.json` ficam no lugar.

Renomear um pacote faz o mesmo no `_meta.json` da equipe. As tags já publicadas continuam com o mesmo prefixo, que é o id. A lista de versões e a abertura de uma versão antiga usam esse id. A pasta no commit antigo é `rules/{id da equipe}/{id do pacote}/`, a mesma de hoje. Não há lista de nomes anteriores nem busca de tag ou pasta pelo nome que saiu de uso.

O nome visível da equipe é único no catálogo. O nome visível do pacote é único dentro da equipe. Duas equipes podem ter pacotes com o mesmo nome, porque a tag distingue pelo id. O conjunto de caracteres do nome e o limite da descrição continuam os mesmos. Item inativo continua sem edição. Equipe, só o administrador. Pacote, membro de equipe ativa.

`rules/_acessos.json` guarda o id da equipe do catálogo, não o nome. A chave continua sendo o id do time no GitHub. Renomear a equipe não abre esse arquivo. Na página de configurações, o id é trocado pelo nome atual para exibir, e o que se grava de volta é o id. A sessão autoriza pelo id. Quem está logado continua membro da mesma equipe depois da troca de nome. O cabeçalho busca a lista de equipes e mostra o nome correspondente àquele id.

A URL usa o id: `/teams/{id da equipe}/{id do pacote}/...`. O título da tela, o menu e o relatório em PDF mostram o nome. Criar equipe ou pacote navega para o id devolvido. Editar não muda o endereço.

Equipe e pacote continuam sem publicar versão. O commit da renomeação é a reescrita de um JSON pequeno, o mesmo tamanho de uma alteração de descrição.
