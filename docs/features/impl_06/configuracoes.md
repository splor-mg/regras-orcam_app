# Configurações de equipes e usuários

Desenvolvimento da página "Configurações", que por enquanto está vazia no app.

## Sobre o login

O login será feito com o próprio github. Apenas membros da organização https://github.com/splor-mg terão acesso liberado ao sistema. Demais pessoas com conta github que não fazem parte da organização não poderão entrar no sistema (em nenhuma página).

**obs --> a fim de permitir que essa organização mude facilmente no futuro, por exemplo, ela não fica hard-coded. A informação da organização fica em uma variável de ambiente GH_ORGANIZATION.

O sistema puxa da organização as informações de times, usuários, owners etc. 

- Os owners são automaticamente (e unicamente) os system admins do sistema.

- Cada time da organização no github terá acesso de editor a uma (ou mais) equipe(s) do sistema. Porém os nomes não são iguais e, portanto, deve haver um dicionário de correspondência na aplicação (nome da organização no github --> equipes que ela pode ter acesso de edição)

- Se um usuário está em mais de um time, ele tem acesso de editor a todos os times dos quais ele faz parte.

- Se algum usuário da organização não estiver atribuído a um time, ele fica só como visualizador (não ganha acesso de edição a nada)


## Descrição da Página Configurações no Sistema

Essa página será acessível apenas por usuários administradores do sistema (usuários marcados com sysadmin --> owners da organização).

A página permite editar o dicionário de correspondencia de times do sistema.

Assim, esse dicionário não fica hard-coded e todas as demais configurações necessárias (de usuários etc) são feitas diretamente no github.


A página tem as seguintes informações:

TITULO: "Configurações"
DESCRIÇÃO (LOGO ABAIXO DO TITULO): "Gestão de equipes e seus acessos: configure os acessos de edição (negrito) no sistema dos times da organização {org.name}"
{org.name} é uma variável, caso o nome da organização mude

Logo abaixo vem o "formulário", em formato de duas colunas, assim:

```
TIME GITHUB         EQUIPES DO SISTEMA

splor/dcaf          DCAF
splor               DCAF, DCMEFO
aid                 
...                 ...
```

Logo abaixo, vem um parágrafo explicativo curto de como funciona a tabela e como editá-la (ex: "...se um time tiver permissão de editar mais de uma equipe no sistema, selecione as equipes correspondentes...")

Ou seja, 
- todos os times da organização já vem listados. se surgir um novo, ele é adicionado no dicionário e fica com correspondencia vazia
- times sem permissoes de edicao --> equipes fica vazio
- Para evitar conflitos, o campo "Equipes do sistema" é na verdade um campo de seleção: ao clicar na caixinha, aparece a lista das equipes ATIVAS no sistema, e pode-se selecionar nenhuma, uma ou mais (inclusive "selecionar todas").
- Se uma equipe mudar de nome, o nome do dicionário muda automaticamente
- Qualquer alteração na lista de times do github também afeta o sistema:
    - se uma equipe é excluída, ela some do dicionário
    - se uma equipe muda de nome, ela muda de nome no dicionário
    - etc


## Mais permissões de um sysadmin

Os sysadmin também são os únicos que conseguem no sistema manejar as equipes, na página "equipes". Ou seja:
- Podem "excluir" uma equipe (o que, assim como nos pacotes, apenas as inativa em _meta.json, a não ser que a equipe não possua pacotes --> nesse caso a exclusão é física).
- Podem ver as equipes inativas e reativar uma equipe
- Podem criar uma nova equipe: (cria uma equipe vazia, sem pacotes, mas com seu respectivo _meta.json no formato esperado de equipes)


OBS: os demais usuários do sistema que não são sysadmin também poderão ver equipes inativas com o botão "ver inativos". Assim como nos pacotes e nas regras, todas as funcionalidades de uma equipe não ficam disponíveis quando ela está inativa --> é apenas para visualizar. Só os sysadmin podem reativar equipes.  

