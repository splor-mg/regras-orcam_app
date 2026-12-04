### Descrição

Atualmente, os decision nodes são um dos grandes problemas em razão da necessidade de consistência entre nomes de funções, nomes de campos etc.

**Dois problemas principais:**

> suponha que a função X chama a função A e utiliza o campo "impostos" criado pela função A para sua tabela de decisão (regra da função X)

1. Se eu altero o nome da função 'A' para 'B', eu tenho que entrar manualmente na função X e alterar o nome da chamada no decision node para B, pois _essa alteração não é automática em cascata_
2. Se eu altero o nome da coluna output da função A para 'impostos_bruto", eu também tenho que entrar manualmente na função X e alterar o nome da coluna utilizada na tabela de decisão, _pois essa alteração também não é feita em cascata_.

Isso gera grande trabalho manual em regras que são chamadas por várias funções e pode produzir muitas inconsistências na aplicação de regras que são silenciosas na hora da geração do problema.

### Garantias de Consistência e Principais Desafios

**Onde garantir as consistências em cascata?** 
- Possivelmente no próprio app será muito difícil garantir essas consistências, porque o próprio app gatilhar essas alterações no momento de salvar pode acabar pesando muito.
- Uma possibilidade seria ter um github actions que faça essas alterações em cascata quando gatilhado por uma alteração que a provoque. Porém, isso pode gerar outro problema: o repositório pode estar recebendo commits de usuário ao mesmo que tempo que o commit do actions e pode dar conflito. No app esses conflitos de commit não acontecem, porque há uma trava de alterações para garantir a sincronia. Mas nesse caso não teria como ter esse controle.


**Qual o peso dessa operação?**
Primeiro, o app ou o actions tem que descobrir, quando uma regra é alterada, quais regras a chamam em decision nodes. Depois, ele tem que alterar cada json correspondente (seja alterando o nome da coluna usada ou o nome da regra).

- A primeira operação pode ser feita de duas formas:
     - Podemos ler arquivo por arquivo daquele pacote de regras buscando por decision nodes e verificando se essa regra Y lida chama a regra X (original alterada). Isso implica em diversas leituras de arquivo + operações de comparação, o que pode ser extremamente pesado em um pacote com muitas regras. 
     - Podemos guardar automaticamente no repositório uma estrutura de dados que informe essas relações de regras que chamam outras. Isso simplifica imensamente a descoberta de quais regras referenciam quais, pois implica na leitura de somente um único arquivo para obter essa informação (seja um banco de dados, um json de metadados etc). Porém, isso implica em manter mais uma fonte central de informações do repositório, o que aumenta os riscos de inconsistência nos arquivos do repo vs "centro de informações" (arquivo orquestrador). Toda vez que o app executar qualquer ação, ele tem mais um arquivo pra atualizar junto.


- A segunda operação não tem como fugir: tem que entrar arquivo por arquivo que referencia o decision node e alterá-lo. Se tiver um arquivo adicional de metadados sobre pode ainda ter que alterá-lo também, mas é só um arquivo nesse caso, o custo é mínimo.


### Benefícios dessa Implementação

Apesar de ser uma adaptação complexa e custosa, ela evitaria grandes bugs silenciosos e erros de aplicação das  regras.


### Tarefas

- [ ] Avaliar qual a melhor alternativa de implementação
- [ ] Imnplementar em conjunto regras de consistência mais explícitas em zendt e no app para **se precaver** dos erros