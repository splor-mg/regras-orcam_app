## GERAÇÃO DE RELATÓRIOS EM PDF

É possível gerar um relatório em pdf de um pacote em uma versão, com uma ou mais regras escolhidas. Sem regra marcada, a geração avisa e não produz o arquivo. Com todas marcadas, o pdf é o do pacote inteiro.

A exportação do relatório transforma cada arquivo json de regra em páginas do pdf, no formato definido no canvas de `is_asps_desp`: a regra agrupada por ano, quando esse campo existir.

- A exportação de um pacote inteiro ("Todas as regras do pacote") exporta as seguintes páginas:
    - Página 01 do pdf: nome do pacote + versão + descrição do pacote + lista de regras
    - Páginas seguintes: versão pdf de cada regra, separadas por algum elemento visual

- A exportação de uma ou mais regras selecionadas exporta somente essas regras. Os títulos começam com letra maiúscula. Um caminho que continua na página seguinte não repete o título.

### REQUISITOS DO PDF

A geração do pdf agrupa a regra por ano, sempre que esse campo existir, com os seguintes detalhes:

- Logo após o título da regra, o grafo aparece desenhado: cada nó numa caixa de fundo claro e borda mais escura da mesma cor, ligadas por setas.

- Um switch node abre com o título dos caminhos (`caminho acao e caminho EI`) e um texto da condição. Cada caminho vem em seguida, com título colorido e borda esquerda grossa da mesma cor. Isso se repete em switch nodes aninhados.

- Um decision table node vira uma série de tabelas, uma por agrupamento lógico de anos, quando o campo ano existir. O agrupamento lógico é a fatia de anos em que o conjunto de linhas que vale é o mesmo: uma linha que cobre 2014, 2015 e 2016 entra em cada fatia em que esse conjunto muda. Para cada agrupamento, a tabela contém apenas as colunas utilizadas naquele agrupamento, com o nome original. O título do nó tem mais destaque que o título do agrupamento de ano. Cabeçalho de fundo cinza e demais células de fundo branco, sem outra cor. Célula sem restrição, numa coluna que o agrupamento usa, aparece como «qualquer». A sintaxe da célula sai em linguagem natural (`startsWith` vira «começa com»). A linha final que só marca o resultado como falso não entra na tabela. A legenda de e/ou não aparece.

- Se o campo ano não existir, o decision table node vira uma tabela só, sem separação em agrupamentos. Continua valendo uma tabela por decision table node, só com as colunas que essa tabela utiliza.

- Um decision node tem o título do nó e, em seguida, «Executa a regra xxx». O conteúdo da regra chamada não é embutido. Descrições gravadas nas linhas da tabela não entram no pdf.

- Um expression node vira um bloco com o nome do nó e a fórmula igual à do json (`campo = fórmula`).

- A fonte do pdf inteiro é Times New Roman.

- Entrada e saída não entram no pdf: só abrem e fecham o cálculo. Um tipo de nó ainda sem regra própria aparece como uma linha com o nome do nó.
