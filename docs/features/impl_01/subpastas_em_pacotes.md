# NEW FEATURE

## Descrição inicial
dentro de um pacote de regras, os gestores podem criar "subpastas" para organizar a lógica do pacote. É o caso de relatórios, por exemplo, que está sendo testado. 

Para evitar confusões especialmente no momento de referenciar as regras em um decision node, as regras em subpastas devem ser apresentadas no sistema ou em uma subpasta de fato dentro do pacote ou com o prefixo do nome da subpasta (ex: "impostos/regra")

Essa lógica de subpastas dentro de um pacote não configura versão nem nada em especial, é apenas uma divisão de organização do pacote. 

Antes de implementar essa mudança, me explique qual organização seria melhor: display em subpastas clicáveis ou com o prefixo

### Resposta da IA

A melhor decisão seria por prefixo pois:
- expõe visivelmente o caminho relativo (bom para decision nodes)
- não contamina a regra de negócio (A UI sugere um quarto nível (equipe → pacote → pasta → regra), misturando organização de arquivo com entidade de negócio)
- Rotas não ficam confusas (a rota atual /teams/:team/:package/:version/:ruleName/:mode ficaria ambígua: impostos seria pasta ou regra?)
- Relatórios, switch de inativas, criação de regra e o menu lateral teriam de carregar um contexto de pasta que não existe no modelo

## Decisão Seguinte

Apesar de o nome explícito com prefixo ser o caminho mais fácil e talvez mais transparente, a escolha da gestão para esse projeto é organizar as subpastas clicáveis, pois facilita muito a organização em grandes repositórios de regras. 

O sistema deve funcionar então da seguinte forma:

- no formulário para criar uma regra o usuário pode escolher colocá-la em uma subpasta ou não. Esse campo do formulário será um dropdown com as subpastas já existentes ou a opção de criar uma nova. Para evitar grandes aninhamentos, vamos deixar fixo o máximo de 2 aninhamentos, ou seja, 2 níveis de subpasta por pacote (ex: "receita/impostos/regra.json")

- No contexto do projeto as subpastas não são lidas como uma nova entidade, mas sim como apenas um contexto de organização. Ou seja, a regra ainda é guardada com todo o seu contexto (ex: "receita/impostos/regra.json"), o que será usado para hints no decision node, por exemplo, não prejudicando a criação destes. 
Para as rotas, após acessar pacote os elementos listados como 'xxx.json' são desenhados como regras clicáveis e os elementos como 'xxx/' são desenhados como pastas clicáveis. O desenho é o mesmo e a lista vertical continua, as diferenças são apenas: 1) regra possui os botões de ações como visualizar, editar e excluir e pasta apenas possui a função de acessá-la ou excluí-la (se selecionado para excluir a pasta, todas as regras dentro são excluídas junto --> a exclusão); 2) a coloração de fundo do card de pasta é levemente mais amarelada (um creme), apenas para diferenciar melhor. A lista vertical continua ordenada mas agora na seguinte ordem de critérios: 1) primeiro as pastas, ordenadas em ordem alfabética; 2) segundo as regras da pasta, também por ordem alfabética.
Regras ganham um novo botão de ação: 'mover' (ícone referente a pastas ou algo nesse sentido). Caso clicado mostra as pastas disponíveis para mover a regra DENTRO do pacote. Seleciona-se a pasta raiz, subpasta ou subsubpasta e clica-se em mover ou em cancelar para não efetuar alterações. O arquivo físico é movido no repositório e a entidade da regra é atualizada com seu novo caminho relativo. O display também é atualizado)

- Quanto às rotas, deve-se implementar de um jeito de não fiquem confusas. Poderia ser por exemplo um marcador (número ou caracter) na rota que indica que aquilo é uma subpasta e não uma entidade.

- As permissões para as ações continuam valendo nas subpastas (apenas membros da equipe editam, excluem etc) pois a subpasta ainda está no contexto de regras de negócio da entidade Regra.

- Relatórios: usa a seleção com o nome completo para facilitar. Ou seja, selecionado um pacote, o dropdown para regra selecionada usa o nome completo com prefixos (ex: "impostos/regra")

- Switch de inativas: subpastas dentro de pacote não tem ideia lógica de ativo ou inativo. A exclusão é de fato física. Se há regras dentro desse pacote, a exclusão da pasta move todas as regras para a pasta principal do backend e as deixa inativas, pois a exclusão de regras não é física, é lógica. Assim, o switch de inativas continua funcionando normal: regras inativas existem apenas na raiz. 

- Menu lateral: mostra as subpastas consolidadas (como clicável e retraível) assim como o restante


## O que foi implementado

A subpasta não virou entidade (sem metadado, versão ou status). Ela é só organização dentro do pacote. A identidade da regra passou a ser o **caminho relativo** no pacote, sem `.json` — por exemplo `receita/impostos/regra`. Esse valor é o que o Git guarda, o que a API devolve em `Regra.nome`, o que o `_meta.json` deve listar ao inativar, e o que o decision node deve usar como chave.

### Backend

Em `backend/load/load_rules.py`, `_rule_location` deixou de cortar a subpasta (`resto.rsplit('/', 1)[-1]`). Arquivos em `rules/{equipe}/{pacote}/receita/impostos/regra.json` viram `nome = "receita/impostos/regra"`. Há validação de no máximo dois níveis na criação/movimentação (`join_rule_path`). Regras já existentes mais profundas continuam visíveis na leitura, para não esconder arquivo do repositório.

A rota antiga `GET/PUT /teams/{equipe}/{pacote}/{versao}/{nome_da_regra}` quebraria com barra no nome (o FastAPI trata cada segmento). Por isso a regra passou a ser identificada por query `?name=`:

- `GET /teams/{equipe}/{pacote}/{versao}` — lista todas as regras da versão, com nome completo (o frontend deriva pastas e arquivos daquele nível)
- `GET /teams/{equipe}/{pacote}/{versao}/rule?name=receita/impostos/regra` — JDM
- `PUT` no mesmo caminho — salvar
- `POST .../rules` — criar com `{ nome, pasta, jdm }` (`pasta` vazia = raiz)
- `POST .../rule/deactivate` — `{ nome }`; se estiver em subpasta, a escrita futura deve mover o arquivo para a raiz antes de inativar
- `POST .../rule/move` — `{ nome, pasta }`
- `POST .../folder/deactivate` — `{ pasta }`; pasta some de fato; regras internas vão à raiz e ficam inativas

Criar, mover, desativar regra e excluir pasta **continuam 501** (a escrita no Git ainda não existe). O contrato e a validação de profundidade já estão no lugar para quando essa etapa for feita.

### Frontend

Marcadores nas rotas, para pasta não parecer regra nem versão:

- pacote / raiz: `/teams/:equipe/:pacote/:versao`
- pasta: `/teams/:equipe/:pacote/:versao/f/receita/impostos`
- regra: `/teams/:equipe/:pacote/:versao/r/view/receita/impostos/regra` (ou `/r/edit/...`)
- nova regra: `/teams/:equipe/:pacote/:versao/new/edit?folder=receita`

Na lista do pacote, pastas vêm primeiro (ordem alfabética, card creme, abrir ou excluir) e depois as regras daquele nível (visualizar, editar, mover, desativar). O título do card da regra é só o arquivo (`regra`); o caminho completo aparece no editor, no relatório e no modal de mover.

Criar regra ganhou dropdown de pasta existente, opção de criar pasta nova (pai + nome, no máximo dois níveis) e um hint da chave que o decision node vai usar.

O switch de inativas some dentro de subpasta (inativas só na raiz). Relatórios listam `impostos/regra`. O menu lateral aninha pastas retráteis como equipe e pacote.

## Por que dessa forma

- **Navegação em pastas** atende a escolha da gestão para repositórios grandes, sem tratar pasta como pacote.
- **Nome completo na identidade** evita colisão (`impostos/aliquota` ≠ `aliquota`) e alimenta o decision node com a mesma chave que o GoRules espera em projetos com diretórios.
- **Marcador `/f/` e `/r/`** separa pasta de regra na URL sem um quarto tipo de entidade.
- **Listagem plana na API** (todas as regras do pacote) evita um endpoint de “conteúdo de pasta”. Relatório, sidebar e picker usam a mesma lista; a pasta atual é só um recorte visual.

## O que isso afeta

- Qualquer tela que mostrava `regra.nome` agora pode receber `pasta/arquivo`. Lista do pacote e sidebar mostram o segmento curto; relatório e editor mostram o caminho inteiro.
- URLs antigas `/teams/.../:versao/:ruleName/:mode` deixam de abrir a regra.
- Clientes da API que buscavam JDM em `/{versao}/{regra}` precisam trocar para `/{versao}/rule?name=`.
- `_meta.json`: entradas de inativos devem ser o caminho relativo. Nome só do arquivo não desativa mais uma regra que está em subpasta.
- Decision nodes em JDMs já gravados: se a chave era só o arquivo e o JSON vive em subpasta, a referência fica inconsistente até ser alinhada ao caminho relativo.
- Permissões não mudam: pasta herda o contexto da regra (só membro cria, move, exclui).

## Riscos da implementação

1. **Escrita ainda é 501.** Mover, criar em pasta, excluir pasta e desativar regra mostram o fluxo na UI, mas não alteram o Git. Sem a etapa de commit, a pasta nova só “existe” depois que a escrita for implementada.
2. **Git não guarda pasta vazia.** A UI deriva pastas dos arquivos `.json`. Pasta sem regra some da lista.
3. **Colisão ao mover/inativar.** Mover `receita/aliquota` para a raiz falha (quando a escrita existir) se já houver `aliquota.json` na raiz. Excluir pasta e desativar regra também empilham arquivos na raiz — precisa de checagem de nome livre nessa etapa.
4. **`_meta.json` antigo.** Itens inativos gravados só com o basename não casam com `impostos/regra`. Regras em subpasta podem aparecer ativas indevidamente até o metadado usar o caminho completo.
5. **Profundidade > 2 já no repositório.** A leitura ainda lista; a UI só permite criar/mover até dois níveis. Pastas mais fundas aparecem na navegação se os arquivos existirem.
6. **Chaves de decision node.** O editor open-source não tem um picker nativo de arquivos. O hint na tela reduz erro, mas o usuário ainda digita a chave no nó. Referências antigas com nome curto quebram a resolução.
7. **Cache de versão no backend** (`_historico`) indexa lista de regras por tag. Depois de um move/commit, o cache de 60s pode servir nome antigo até expirar — relevante quando a escrita existir.
8. **Query `name` com caracteres especiais.** O frontend envia `encodeURIComponent`; o FastAPI decodifica. Nomes com `?` ou `#` seriam problemáticos; a UI de criação só aceita `[A-Za-z0-9_-]`.

## Partes que devem ser observadas

- Pacote **relatorios** (o caso em teste): conferir se as subpastas reais aparecem como cards creme, se clicar entra só naquele nível, e se o JDM de uma regra aninhada abre por `?name=pasta/arquivo`.
- `_meta.json` do pacote: conferir o campo usado hoje (`inativo`) e passar a gravar caminho relativo na etapa de escrita.
- Ao implementar commit: criar regra deve gravar `rules/{equipe}/{pacote}/{pasta}/{nome}.json`; mover é rename no Git; excluir pasta é rename de todos os json internos para a raiz + inclusão no `_meta` + remoção da árvore da pasta.
- Decision nodes do pacote de teste: abrir um grafo que chama outra regra e ver se a chave já é `pasta/arquivo` ou ainda o basename.
- Menu lateral: expandir pacote com dois níveis (`receita/impostos/regra`) e confirmar que pasta, subpasta e regra são três linhas distintas.
- Relatório: o `<select>` de regra deve mostrar `impostos/regra`, não só `regra`.
- Troca de versão com `/f/...` na URL: se a pasta não existir na tag escolhida, a tela volta para o pai/raiz.
- Não criar pasta chamada de forma que confunda leitura humana com pacote ou versão; o marcador da rota já evita ambiguidade técnica (`/f/` vs `/r/`).
