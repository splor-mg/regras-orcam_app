## IDEIA

Renomeação de Regra
Move o conteúdo da regra para o novo arquivo.

Implicações:

- Referências em _meta.json do pacote devem ser modificados para receber o novo nome.
- Conflito em decision nodes que referenciam aquela regra (!) --> necessidade de alterações em cascata para manter a integridade


A regra em si precisa ser sim o nome do arquivo .json, pois a ferramenta que é usada para aplicar regras (em outros projetos) depende disso. Aqui a modificação não é tão cara --> uma renomeação = uma movimentação de arquivo por vez. (Pode pesar se o arquivo for muito grande)

A mudança do nome gatilha também a mudança em _meta.json. O commit só vai se as duas coisas derem certo para evitar dessincronização.

Ponto Principal: com a alteração do nome de uma regra, todas as regras que a chamam via decision nodes devem ter o "key" do decision node modificado. Para isso, existem duas opções:
- percorrer os json das regras para saber quais regras chamam a regra X modificada em decision nodes e modificá-los
- ter guardado em _meta.json uma relação de dependencias (regra X --> regra Y, regra Z), que armazena para cada regra, uma lista de regras que dependem dela em decision nodes. Essa opção implica em alterações na criação e edição de regras (se criamos ou alteramos um decision node, tem que atualizar a lista do _meta.json), na renomeação de regras (renomear em _meta.json) e na exclusão (excluir a lista da regra. Também, impedir que uma regra seja excluída se ela é chamada por decision nodes em outras regras para garantir integridade --> com mensagem de aviso do problema).

**Dúvida:** vale a pena essa segunda opção? (guardar uma estrutura de dados dentro de _meta.json que informa quais regras mencionam outras pra nao precisar percorrer todas pras alterações em cascata do decision node) qual opção faz mais sentido