# Descrição Geração de Versões e Changelog

Cada pacote possui seu versionamento próprio e seu changelog (Changelog.md) próprio. Um pacote possui as seguintes estruturas fundamentais:
```
pacote/
    _meta.json
    changelog.md
    *regras (arquivos.json)
```

Os arquivos _meta.json e changelog.md são arquivos de "metadados", que abordam, respectivamente, 1) quais regras estão inativas, 2) quais mudanças ocorreram em cada versão.

Apesar de o repositório ser acessível por membros da organização e editáveis diretamente (via pull requests para não comprometer a integridade do pacote de regras), a premissa essencial desse projeto é que todos o membros da organização somente farão mudanças nas regras PELA INTERFACE DO APLICATIVO, de forma que este deve garantir o bom funcionamento das regras de negócio. 

## Alterações no Repositório

Na interface do app, só algumas ações afetam o repositório git fonte das regras:

- Criação de novo pacote (cria automaticamente a pasta e o _meta.json e changelog.md. Altera o arquivo _meta.json da equipe incluindo o pacote, sua descrição informada e status)
- Exclusão de pacote (no arquivo _meta.json da equipe troca o status do pacote para inativo)
- Reativação de pacote (no arquivo _meta.json da equipe troca o status do pacote para ativo)

- Criação de nova regra (cria o arquivo *.json da regra no pacote)
- Exclusão de regra (no arquivo _meta.json do pacote, insere a regra na lista de inativos)
- Edição de regra (no arquivo _meta.json do pacote, retira a regra da lista de inativos)
- Movimentação de uma regra para uma subpasta dentro do pacote (cria a subpasta no pacote se não existir e muda a regra para essa subpasta)

- Criação de equipe¹ (inclui a equipe, sua descrição e status no arquivo _meta.json da raiz e cria a pasta com o nome da equipe e o arquivo _meta.json)
- Inativação de equipe¹ (troca o status da equipe para inativo em _meta.json da raiz)
*¹ação realizada somente por usuário com permissão de sys admin*


Qualquer outra tarefa de navegação no aplicativo (troca entre páginas etc) não muda o repo remoto, muda somente o que é displayed para visualização no app.

Sendo assim, deve-se existir uma ação de recarregar algo (seja a tree inteira ou algum elemento específico do cache) que ocorre somente quando uma ação de alteração no repositório é efetuada [com exceção, é claro, do primeiro carregamento feito ao acessar o site/ fazer login].


# Visualização de Versões Anteriores

## No pacote como um todo

No app, é possível visualizar uma versão anterior (histórica) das regras de um pacote. Isso significa que o usuário pode selecionar em um dropdown as versões existentes daquele pacote em específico no repositório.

Lembrando que como o repositório é um só, a criação de tags para versionamento leva junto o prefixo com o nome do pacote (ex: "relatorios/v0.1.0), para que a "linha do tempo individual de cada pacote" possa ser criada/reproduzida.

O acesso padrão do app é a main, isto é, o estado atual de todos os pacotes conforme o último commit registrado. Porém, quando selecionada uma versão para visualização o Estado daquele pacote é recarregado para o Estado daquele commit para o qual a tag aponta. Essa alteração não deve afetar o cache dos demais pacotes!!! 

ATENÇÃO - CASOS BÁSICOS:
- se eu mudar a visualização no pacote 'X' para uma versão anterior e logo depois clicar no menu lateral em uma regra do pacote 'Y', a página da regra de 'Y' deve continuar carregando a versão do principal (da main/último commit). Se logo depois eu clicar de novo em X ele volta para a visualização do estado da main.
- se eu mudar a visualização no pacote 'X' para uma versão anterior e logo depois clicar em uma regra deste pacote, a página da regra deve carregar a regra nessa versão escolhida! Ao clicar no botão "voltar", o pacote 'X' deve continuar na versão selecionada, sem voltar pro estado da main. Ou seja, enquanto eu não sair daquele pacote (e só navegar por ele/ dentro dele) a minha versão selecionada se mantém (mudando a seleção eu mudo para a nova versão escolhida). 

