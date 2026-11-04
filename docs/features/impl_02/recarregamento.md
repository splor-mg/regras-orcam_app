# Descrição

O projeto iniciou-se com um recarregamento a cada 60 segundos do cache, para que não se tenha que recarregar a árvore github a cada chamada de comando. 
Enquanto ninguém chama a API depois desses 60s, nada é recarregado. O JDM de uma regra, por outro lado, fica em _catalogo_jdm indexado pelo sha do blob e não segue esse TTL.

## Problema

Testando no app do navegador, as ações têm se mostrado lentas rapidamente.
Quando o primeiro carregamento é feito, todos os acessos são rápidos. Porém, de repente em algum momento tem-se uma "pausa" que recarrega e deixa lento do nada. 


Sabe-se que o repositório de regras sofrerá alterações APENAS por este aplicativo. Ou seja, eu não preciso ficar recarregando de tempos em tempos pra "ver se mudou alguma coisa" se eu SEI quando mudou. 
Quando muda?
- Nova regra criada
- Regra alterada
- Regra excluída
etc etc

Só navegação pelo aplicativo, não altera nada no repo remoto. 

Sabe-se também que TODA mudança no repo feita pelo aplicativo gera versão nova.

## Solução
- **Recarregar apenas o que é necessário**: quando eu edito uma regra e salvo por exemplo, isso vai gerar um commit que afeta um único arquivo. Se eu pego o sha gerado após salvar, eu consigo recarregar só esse ponto do meu código sem precisar recarregar toda a árvore do github. Ou seja, cada ação efetuada que afeta o repo remoto gera o recarregamento apenas daquilo que ela afeta, seja no número de versões, em um arquivo JDM, em um arquivo _meta.json etc
    -- Quando eu recarrego uma árvore inteira de novo?? Quando eu filtro no app uma versão histórica? [dúvida]
    -- Ainda sim seria necessário ter um trigger de tempo para recarregamento por algum motivo específico? [dúvida]

- **Recarregar apenas no escopo do pacote**: versões são selecionadas apenas dentro de pacotes. Quando eu escolho a visualização de uma versão, eu estou escolhendo a visualização DENTRO DAQUELE PACOTE, e isso deve ficar devidamente encapsulado, ou seja, quando eu seleciono para ver uma versão antiga do pacote isso não afeta o restante da minha árvore (fora daquele pacote).

- **Recarregar apenas o que está sendo usado/visualizado?**

- **Recarregamento de tags aproveitado** --> ao invés de reler todas as tags o tempo todo, guarda a relacao de tags e quando for oportuno recarrega a primeira pagina da lista de tags e ve se surgiu uma nova, trazendo só as novas (assim só precisa navegar por todas as pags de tag 1 unica vez)