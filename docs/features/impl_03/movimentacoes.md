# Movimentação de regras

## O problema das Subpastas

Quando eu movimento uma regra para uma subpasta, eu gero um problema: o "key" dentro dessa regra e o "key" de outras regras que a referenciam. 

- Como já está (limite de profundidade = 2, apenas commit - não gera versão, possível movimentar entre subpastas, etc)
**obs: deixar "Pasta principal" em negrito

Problema: **decision nodes**
- Quando uma regra possui um decision node, simplesmente mudar o arquivo físico de pasta não muda o conteúdo das regras que a referenciam. Pra identificar quais regras a referenciam e mudar internamente os "key", isso geraria um custo de percorrer todos os JDM (conteúdo), e reescrever cada arquivo no local certo. 


## Solução Encontrada: Flags de categorias

- É só um metadado personalizado. Escrita sempre no arquivo _meta.json, precisa de um gerenciamento de categorias e um gerenciamento das categorias atribuídas a cada regra.

- Categoria tem nome (único) e cor (pode se repetir)
- Regra pode ter categoria (ou não)

SOLUÇÃO MAIOR:
O usuário pode selecionar a forma de visualização da página de regras. Ele pode ver as categorias apenas como "flags" coloridas ao lado dos nomes das regras OU ele pode ver as categorias como se fossem "subpastas" coloridas (no mesmo formato em que temos hoje no sistema, mas a cor de fundo da subpasta é a cor da flag com transparência de 50%)

Para selecionar o modo de visualização, no mesmo "container" em que está o nome do pacote, mas alinhado à direita, tem 2 ícones (botões) de seleção, um indicando a visualização em formato de "flags" e outro indicando o formato de subpastas. A visualização selecionada no momento fica em destaque (relevo mais alto)

Ao invés de termos os botões de "mover" as regras (toda essa parte referente a subpastas físicas e movimentação pode ser excluída do código para não poluir), temos um ícone (botão) para atribuir categoria a uma regra, o que abre uma lista de seleção das categorias já existentes (bolinha com a cor da categoria + o nome ao lado) ou "Criar nova categoria".

As categorias são gravadas em _meta.json. Exemplo de como fica o arquivo:

```json
{
    "inativo": [
        "regra_teste",
        "regra2"
    ],
    "categoria_cor": {
        "receita": "#F54927",
        "despesa": "#F54925"
    },
    "categoria_regra": {
        "is_asps_desp": "despesa"
    }
}
```

categoria_cor guarda as categorias existentes e suas cores
categoria_regra guarda as categorias atribuídas a cada regra

Se eu tenho uma regra em que já atribuí uma categoria eu posso desatribuir a categoria ou mudar de categoria pelo mesmo botão inicial de seleção de categoria.

É possível mudar a cor de uma categoria existente ou até seu nome, excluir categorias existentes e criar novas sem necessariamente atribuí-la a alguma regra. A seleção de cor exibe um painel de mapa rgb para escolha. 


OBS - RISCOS:
- possíveis falhas no commit que podem gerar uma diferença entre o que o usuário está vendo no momento em que criou a categoria ou atribuiu uma categoria e o que de fato foi gravado e vai se reproduzir para todos os usuários/todas as sessões.


### commits

O padrão dos commits de categoria é:

*mensagem do commit:
- "Atribui categoria xxx a regra yyy"
- "Cria categoria xxx"
- "Altera categoria xxx"

*changelog (exemplos):

```json
  {
    "date": "2026-11-03",
    "author": "Usuário de desenvolvimento",
    "type": "Criação de Categoria",
    "target": "receita",
    "description": "Cria categoria receita - cor #hhgdfgh",
    "version": "v2.1.0"
  },
```
(target --> nome da categoria criada)


```json
  {
    "date": "2026-11-03",
    "author": "Usuário de desenvolvimento",
    "type": "Alteração de Categoria",
    "target": "receita",
    "description": "Altera cor da categoria receita: #hjshjdf --> #kmkktyj",
    "version": "v2.1.0"
  },
```
(target --> nome da categoria alterada)


```json
  {
    "date": "2026-11-03",
    "author": "Usuário de desenvolvimento",
    "type": "Atribuição de Categoria",
    "target": "is_asps_desp",
    "description": "Atribui categoria receita à regra is_asps_desp",
    "version": "v2.1.0"
  },
```
(target --> regra)


OBS: quando um novo pacote é criado, o _meta.json deve se iniciar com os dicionarios categoria_cor e categoria_regra vazios.
