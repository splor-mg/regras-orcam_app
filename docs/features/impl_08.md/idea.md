Minha ideia para solucionar os dilemas de renomeação de equipe e pacote é a seguinte:


## EQUIPES
- ao invés de a pasta no repositório ser armazenada com o nome dado à equipe, o app criaria um identificador único para cada equipe e esse seria o nome da pasta no github. A criação da equipe no app continua normal: o usuário informa um nome e uma descrição. Porém ao invés desse nome virar o nome da pasta no github, esse nome entra junto com a descrição no _meta.json. Exemplo de _meta.json:

```
{
  "id_1": {
    "nome": "DCPPN",
    "descricao": "Diretoria Central de Planejamento, Programação e Normas",
    "superintendencia": "SCPO",
    "status": "inativo"
  },
  "id_2": {
    "nome": "DCAF",
    "descricao": "Diretoria Central de Análise Fiscal",
    "superintendencia": "SCPO",
    "status": "ativo"
  }
}
```

> id_1 e id_2 foram apenas placeholders de exemplo. No local deles ficaria o id de verdade

Assim, o procedimento de renomeação de uma equipe seguiria apenas o seguinte fluxo:
- entrar no _meta.json, encontrar o objeto referente àquela equipe a partir do seu id e modificar o campo "nome".

No app, o nome que aparece da equipe continua sendo esse nome informado pelo usuário (sendo lido agora de _meta.json).


Quanto ao arquivo _acessos.json, preciso avaliar o que é mais barato e melhor para o funcionamento do app: guardar o nome da equipe ou guardar o seu id. 
- Se guardar o nome, o arquivo _acessos também teria que sofrer modificação no momento de alteração do nome de uma equipe.
- Se guardar o id, o arquivo não sofre modificação, mas aí na página de configuração de acessos do app o id teria que ser "convertido" pelo nome para exibir o nome corretamente (assim como já é feito com os nomes de equipes advindos da organização do github)


## PACOTES

Mesma ideia --> o nome da pasta no github é um id único e, assim, a renomeação não movimenta nenhum arquivo, apenas troca o nome em _meta.json. 

No caso do pacote, as tags de versões também carregariam o id ao invés do nome do pacote. Assim, não é preciso ficar guardando lista de nomes antigos, nem ficar buscando essas listas nas tags. A leitura de tags nunca mudaria, mesmo se um pacote muda de nome. 

Exemplo:

suponha que o pacote de nome "X" tem id "AA123", as tags seriam guardadas como "AA123/v0.0.00"

