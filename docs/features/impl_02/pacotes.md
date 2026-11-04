# Gerenciamento de pacotes

**Descrição da ação**: implementar funcionalidade de criação de novo pacote no app

## CRIAÇÃO DE PACOTE
!! Só pode ser criado se o usuário que criou for membro da equipe. O botão nem mesmo deve aparecer para o usuário sem a permissão de acesso. 

Na página de pacotes de uma equipe deve aparecer a opção "criar novo pacote" que abre um formulário com as seguintes perguntas:

- Nome do pacote
    *Validações:
    - nome não pode conter '/' nem caracteres que possam atrapalhar a leitura da pasta no github
    - Não pode haver pacotes de mesmo nome no repositório como um todo --> nem entre equipes distintas, nem dentro da mesma equipe. Uma mensagem deve ser exibida em caso de erro: "O nome xxx já existe em DCAF/xxx. Nomes de pacotes devem ser únicos." [por exemplo]

- Descrição do pacote
    *Validações: livre, campo de texto [máximo de caracteres]. Aparece uma mensagem pequena em itálico abaixo do campo indicando para a pessoa o que escrever: "Descreva em poucas palavras o objetivo do pacote e que tipo de regras irá conter."

- Ao clicar em salvar, é criada uma pasta com:
1. o nome do pacote (como nome da pasta)
2. o arquivo _meta.json dentro da pasta com a seguinte lista vazia:
```json
{
    "inativo": []
}
```
3. O arquivo changelog.json dentro da pasta com a seguinte entrada inicial vazia:
```json
{
}
```

- O arquivo _meta.json da pasta da equipe é atualizado para receber as descrições do novo pacote, como no exemplo:
```json
{
  "relatorios": {
    "descricao": "pacote que contém as regras de receitas e despesas baseadas em leis...",
    "status": "ativo"
  },
  "reest": {
    "descricao": "pacote auxiliar",
    "status": "inativo"
  }
}
```
O pacote é criado por padrão com status ativo. Quando o pacote é criado, não é commitada uma versão inicial ainda até que se altere/crie um primeiro arquivo.

*Na visualização do app assim que criado o pacote fica assim:
- Botão de selecionar versão --> não aparece
- Botão de "Histórico de versões" --> não aparece
Na tela fica a mensagem "Não há movimentações nesse pacote ainda. Crie a sua primeira regra em "Nova Regra""

## EXCLUSÃO DE PACOTE
!! Só pode ser excluído se o usuário for membro da equipe. O botão nem mesmo deve aparecer para o usuário sem a permissão de acesso. 

Um pacote pode ser excluído apenas por membros da equipe, diretamente no sistema, e sua exclusão é apenas lógica (atualiza status de _meta.json de ativo para inativo) EXCETO NO CASO EM QUE NÃO HÁ REGRAS DENTRO DO PACOTE. 
Ou seja, se um pacote é uma pasta vazia, apenas com o arquivo _meta.json, significa que ele foi criado mas nunca recebeu regras. Nesse caso, quando ele é excluído no sistema a exclusão da pasta também é física no github, para evitar o acúmulo de lixo.

A exclusão de um pacote que contém regras não implica no aumento de versão do pacote. Ele "congela" em sua última versão commitada. 