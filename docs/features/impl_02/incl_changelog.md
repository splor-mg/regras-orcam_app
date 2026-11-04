# CHANGELOG

**Descrição da mudança**: Implementação de um arquivo changelog para cada pacote.

Para poder reproduzir relatórios de auditoria depois, o app deve registrar mudanças feitas em um pacote em um arquivo changelog. 

Dentro de cada pacote deve existir um arquivo changelog.json que traz um array ordenado de blocos com informações sobre cada mudança realizada.

Cada bloco de informações informa:
--> id do commit
--> autor da mudança
--> data/hora da alteração
--> arquivo alterado
--> tipo de mudança
--> descrição da mudança

Exemplo:
```json
[
  {
    "commit": "hjfhsdjfdfnbd",
    "date": "2026-10-28",
    "author": "Laura Generoso",
    "type": "movimentacao",
    "target": "config/system_rules.json",
    "description": "Atualização das regras de validação de dados de entrada e ajuste nos parâmetros de timeout."
  },
  {
    "commit": "khnfjdhjfhdj",
    "date": "2026-10-15",
    "author": "Carlos Silva",
    "type": "criacao",
    "target": "data/schema_v1.json",
    "description": "Inclusão do campo 'status' no esquema padrão de integrações."
  }
]
```

identificador do commit
*autor --> nome do usuário
*tipo de mudança --> criação de regra, movimentação de regra (em subpastas), exclusão/inativação ...
*target --> regra JDM alterada. 
*description --> descrição que será informada pelo autor da mudança no momento de salvar a mudança EM ALGUNS CASOS ESPECÍFICOS. 


Na interface gráfica, funciona da seguinte forma:


## CRIAÇÃO DE REGRA
Ao construir a nova regra e clicar em salvar, o app abre uma caixa pop-up que pergunta "Descreva em poucas palavras o motivo de criação da regra" e o botão confirmar salvamento ou cancelar [obs --> preenchimento obrigatório]
Confirmado, ele cria automaticamente o bloco do changelog com o parâmetro "type" definido como "Nova Regra", o "target" sendo o nome do arquivo criado e "description" com a descrição passada pelo autor. 

## EXCLUSÃO DE REGRA
Ao clicar em excluir uma regra, o app abre uma caixa pop-up que pergunta "Descreva em poucas palavras o motivo de exclusão da regra" e o botão confirmar exclusão ou cancelar [obs --> preenchimento obrigatório]
Confirmado, ele cria automaticamente o bloco do changelog com o parâmetro "type" definido como "Exclusão de Regra", o "target" sendo o nome do arquivo excluído/inativado e "description" com a descrição passada pelo autor.

##  EXCLUSÃO DE SUBPASTA
Ao clicar em excluir uma pasta, o app pergunta conforme descrito anteriormente em outros requisitos do projeto se a exclusão é da pasta e todas as regras ou só da pasta. 
Nesse caso, não há caixa pop up pedindo descrição.

Se o autor seleciona "Excluir a pasta e todas as regras", o bloco do changelog é gravado com o parâmetro "type" definido como "Exclusão de Pasta", o "target" sendo o nome da pasta excluída e "description" com a descrição "Exclusão da pasta e inativação de todas as suas regras.".
Se o autor seleciona "Excluir apenas a pasta", o bloco do changelog é gravado com o parâmetro "type" definido como "Exclusão de Pasta", o "target" sendo o nome da pasta excluída e "description" com a descrição "Exclusão da pasta e movimentação de todas as suas regras para a raiz do pacote.".

## EDIÇÃO DE REGRA
Ao editar uma regra e clicar em salvar, o app abre uma caixa pop-up que pergunta "Descreva em poucas palavras a edição realizada e sua motivação" e o botão confirmar salvamento ou cancelar [obs --> preenchimento obrigatório]
Confirmado, ele cria automaticamente o bloco do changelog com o parâmetro "type" definido como "Regra Modificada", o "target" sendo o nome do arquivo modificado e "description" com a descrição passada pelo autor. 

## MOVIMENTAÇÃO INDIVIDUAL DE REGRA
Ao movimentar uma regra para uma subpasta do pacote, o app não abre caixa pop-up.
Confirmado, ele cria automaticamente o bloco do changelog com o parâmetro "type" definido como "Regra Movimentada", o "target" com o nome da regra movimentada e "description" indicando a movimentação com uma seta (ex: "description": "A/regra --> B/regra" ).

# VISUALIZAÇÃO DAS MUDANÇAS NA INTERFACE

Na página do pacote, terá um novo botão escrito "Visualizar Histórico". Esse botão leva para uma página de visualização do changelog. 

O changelog é então formatado em uma lista vertical de tabelas, cada tabela contendo o resumo de commits de uma tag de versão.

Exemplo:
```
*versão atual*
| Data | Autor | Tipo | Alvo | Descrição |
| ----| ---- | ---- | ---- | ---- |
| 04/10/2026 | David X | Nova Regra | is_asps_desp | Nova lei xxx que exige indice constitucional |
| 03/10/2026 | Ana Maria | Regra Modificada | is_impostos | Correção de bug que quebrava a regra |

v0.1.0
| Data | Autor | Tipo | Alvo | Descrição |
| ----| ---- | ---- | ---- | ---- |
| 01/10/2026 | David X | xxxx | xxxx | xxxx |
| 28/09/2026 | Ana Maria | xxxx | xxx | xxxx |

v0.0.1
| Data | Autor | Tipo | Alvo | Descrição |
| ----| ---- | ---- | ---- | ---- |
| 25/09/2026 | Warley | xxxx | xxxx | xxxx |
```

*Versão atual se refere aos commits **referentes ao pacote** que ainda não foram "encapsulados" em uma tag de versão

A página contém o botão voltar assim como as outras páginas etc. O voltar retorna para a visualização do pacote.