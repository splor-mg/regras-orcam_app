# Diagnóstico de performance, código e segurança

Leitura do código em 4 de novembro de 2026. Cobre o backend FastAPI (`backend/main.py` e `backend/load/`) e o frontend React (`frontend/src/`). Não houve medição com carga real no GitHub: os tempos abaixo são o que o fluxo de chamadas obriga, não um benchmark de laboratório.

## Resumo

O catálogo em memória, depois do primeiro carregamento, responde listas pequenas (5 a 50 regras) sem esforço. A lentidão perceptível vem de outro lugar: a página de regras espera uma ida ao GitHub só para montar o seletor de versões; cada navegação joga fora o que já foi buscado; o editor GoRules (Ant Design, Monaco, React Flow e o WASM do Zen) entra no pacote de todas as páginas; um PDF de muitas regras baixa cada JSON em série e fica preso na memória do processo.

A paginação no servidor não muda esse quadro até cerca de 50 regras. Em 200 regras vale paginar ou virtualizar a lista e, sobretudo, as linhas do histórico e a geração do PDF.

Segurança: digitar a URL da interface exige uma sessão no navegador, mas essa sessão é um formulário sem senha. A API não lê o token. Qualquer cliente alcança leitura e escrita de qualquer equipe, com o autor do commit vindo do corpo do pedido.

Login com GitHub é viável no EasyPanel e dá para reaproveitar organização, times e o e-mail do usuário no commit. Isso substitui o Zitadel como portaria, desde que a API passe a confiar só na identidade verificada.

---

## Como os dados circulam

Não há banco. O processo Python guarda um catálogo global (`_catalogo` em `backend/main.py`): a árvore inteira do repositório, equipes, pacotes, regras da ponta e a lista de versões. A primeira requisição que precisa disso chama o GitHub (metadados do repo, branch, árvore recursiva, todas as tags e cada `_meta.json`). As seguintes leem a memória do processo.

Três outros caches crescem e não expiram:

| Cache | O que guarda | Quando nasce |
| --- | --- | --- |
| `_blob_cache` (`backend/load/helpers.py`) | JSON de qualquer blob já lido (meta, changelog, JDM) | primeira leitura daquele SHA |
| `_catalogo_jdm` (`backend/main.py`) | o mesmo JDM, indexado pelo SHA da regra | abrir regra ou gerar PDF |
| `_historico` (`backend/main.py`) | lista de regras de uma versão antiga | primeira abertura daquela tag |

Uma gravação atualiza a árvore em memória e apaga o histórico daquele pacote. Um commit feito direto no GitHub fica invisível até uma gravação falhar e forçar `_reload_from_github()`.

O frontend não tem cache entre páginas. `useFetch` e os `useEffect` das telas disparam de novo a cada entrada. O menu lateral (`Sidebar`) busca equipes por conta própria, em paralelo com a página.

---

## Carregamentos desnecessários

### Página de regras

`RulesPage` espera três pedidos em paralelo e só então pede a lista:

1. `GET .../versions` — no backend, `refresh_new_tags` chama a API de tags do GitHub em toda abertura de pacote, mesmo com o catálogo quente.
2. `GET /teams/{equipe}` — filtro em memória, para achar a descrição do pacote.
3. `GET .../categories` — na versão atual o `_meta.json` já está no cache de blobs; o pedido HTTP da página continua existindo.
4. Em seguida, `GET .../{versao}` ou `.../status/inactive`.

A lista, que é o conteúdo da tela, fica atrás do pedido de tags. Trocar o interruptor de inativos repete os quatro. Voltar do editor também: o estado da lista morre com a página.

Abrir uma versão antiga acrescenta `tree_at`: a árvore recursiva do commit inteiro, não só a pasta do pacote. A lista de regras fica em `_historico`; a árvore em si é descartada, mas o download acontece de novo para cada tag ainda não vista.

### Menu lateral e páginas vizinhas

Em `/teams`, a página e o `Sidebar` chamam `GET /teams` ao mesmo tempo. Expandir um pacote no menu chama de novo a lista de regras da versão atual e a segura no estado do React até o fim da sessão. Com vários pacotes abertos, o menu acumula todas essas listas, à parte do que a página já mostrou.

`ReportsPage` repete o mesmo encadeamento (equipes, pacotes, versões, regras) e ainda guarda no estado cada combinação já escolhida (`packagesByTeam`, `versionsByPackage`, `rulesByVersion`), sem teto.

### Editor

`RuleEditorPage` busca o JDM e, no mesmo instante, a lista de regras ativas e a de inativas. As duas listas só servem para impedir nome duplicado na criação. Visualizar uma regra não precisa delas. O modo estrito do React, em desenvolvimento, dispara esses efeitos duas vezes.

### PDF

`GET /reports/pdf` percorre as regras escolhidas e, para cada SHA ainda não visto, faz um `GET` síncrono de blob. Duzentas regras frias são duzentas idas ao GitHub, uma depois da outra, dentro de um único pedido HTTP. O PDF inteiro é montado em memória e só então devolvido.

### O que já está enxuto

A listagem não manda o JDM, só nome, pacote aninhado, flag ativa e SHA. Equipes e pacotes, com o catálogo quente, são filtro em memória. O histórico agrupado fica em cache pela SHA do `changelog.json`. Há conexão HTTP keep-alive com `api.github.com`.

---

## Memória

O volume de 5, 10 ou 50 regras de metadados é irrelevante (dezenas de quilobytes). O que cresce sem limite é o tempo de vida do processo:

- Cada JDM aberto ou impresso permanece em `_blob_cache` e `_catalogo_jdm` até o processo reiniciar. Duzentos grafos de tabela grande passam fácil de dezenas de megabytes e nunca saem.
- `_historico` acumula uma cópia da lista por tag visitada. O objeto `Regra` inclui o `Pacote` e a `Equipe` inteiros, repetidos em toda regra.
- `_catalogo.tree` é a árvore recursiva do repositório. Cada gravação copia todos os itens em `_patch_tree`.
- No navegador, o custo fixo é o bundle do editor, presente em qualquer rota porque `App.tsx` importa `RuleEditorPage`, que importa `JdmEditorAdapter`. O ponto de entrada de `@gorules/jdm-editor` puxa `antd`, `@monaco-editor/react`, `monaco-editor`, `reactflow` e o WASM do Zen. Monaco sozinho é o maior pedaço. Não há `React.lazy` nem rota separada para o editor.
- `ReportsPage` e o `Sidebar` retêm listas já vistas durante a sessão.

Não há vazamento óbvio de listener ou timer. O excesso é cache sem despejo e um bundle que toda página paga.

Dependências Python declaradas em `backend/pyproject.toml` e sem nenhum `import` no código da aplicação: `zen-engine`, `pandas`, `openpyxl`, `pyarrow`. Elas não ocupam RAM por requisição. Entram na imagem e no tempo de instalação no EasyPanel.

---

## O que compromete a velocidade

Em ordem do que o usuário sente:

1. **Primeira requisição depois que o processo sobe.** Árvore recursiva, tags paginadas e um blob de meta por equipe e por pacote, em HTTP síncrono. Quem abre o site nesse instante espera o GitHub inteiro. Quem vem depois encontra o catálogo pronto, possivelmente defasado em relação a commits externos.

2. **Seletor de versões no caminho crítico da lista.** `get_package_versions` consulta tags em toda visita à página de regras e à de relatórios. A lista em memória só começa a ser pedida quando essa resposta volta.

3. **Navegação sem cache no cliente.** Lista, editor e volta à lista refazem os mesmos GETs, inclusive a ida às tags.

4. **Bundle do editor em todas as rotas.** O primeiro carregamento do site baixa Monaco, Ant Design e o grafo mesmo para quem só vai olhar equipes.

5. **PDF de pacote grande.** Blobs em série, mais a renderização fpdf de todas as regras no mesmo processo, segurando o worker. Com um worker só (o `uvicorn.run` de `backend/main.py`), um PDF longo atrasa as outras requisições que caem no mesmo processo. O `Lock` de escrita já serializa commits; o PDF não usa esse lock, mas compete pelo mesmo processo e pelas mesmas conexões com o GitHub.

6. **Versão antiga.** A primeira abertura de cada tag baixa a árvore recursiva do commit.

7. **Histórico gordo numa versão só.** A tela pagina grupos de versão de 4 em 4 (`PAGE_SIZE` em `ChangelogPage`). Um grupo "versão atual" com centenas de linhas (um pacote de 200 regras, cada uma criada ou editada) renderiza a tabela inteira. A paginação atual não corta essas linhas.

8. **Payload repetido.** Cada regra da lista repete o pacote e a equipe. Em 200 regras isso é centenas de quilobytes, ainda aceitável na rede, e peso inútil na serialização.

9. **Fontes do PDF no EasyPanel.** `backend/reports/pdf.py` procura Times New Roman ou Liberation no sistema e, se não achar, usa a fonte núcleo `Times`. Os arquivos `backend/reports/fonts/DejaVuSans*.ttf` não são referenciados. Num container Linux mínimo a geração segue funcionando com a fonte núcleo; o tempo perdido é só a checagem dos caminhos. Não é a causa de lentidão. É um ponto de deploy: acentuação portuguesa na fonte núcleo do fpdf2 cabe em cp1252, então o texto sai, desde que o container não troque essa família.

10. **CORS preso em localhost.** `backend/main.py` só libera `localhost:3000` e `localhost:5173`. No EasyPanel, se o navegador chamar a API em outra origem, o browser bloqueia a resposta. O sintoma parece "o site não carrega". O proxy do Vite (`/api` → porta 8000) existe só no `npm run dev`. O build de produção não tem proxy. Sem um reverse proxy no EasyPanel encaminhando `/api` para o backend na mesma origem, o frontend publicado não alcança a API.

---

## Código legado

Trechos que ficaram depois da função correspondente ter sido substituída ou nunca ligada à interface:

| Onde | Situação |
| --- | --- |
| `GET /teams/{equipe}/{pacote}` (`get_rules` em `backend/main.py`) | lista só as regras ativas da ponta. O frontend usa sempre a rota com versão. Nenhuma chamada em `frontend/src`. |
| `getCurrentUser` / `GET /me` | o cliente existe em `frontend/src/api.ts` e não é chamado. O endpoint responde 501. |
| Ramo `status === 501` em `RulesPage` | mensagem de "listagem de inativas ainda não disponível". O backend já implementa `.../status/inactive`. |
| Ramo 501 em `ReportsPage` | mensagem de "PDF ainda não implementado". `GET /reports/pdf` gera o arquivo. |
| `folder_of` e `join_rule_path` em `backend/load/load_rules.py` | apoio a criar regra dentro de subpasta. A criação em `main.py` rejeita barra no nome. `join_rule_path` só é reexportado; ninguém chama. A leitura ainda aceita JSON que já esteja em subpasta (`_rule_location`). |
| `backend/sample.py` | mini API de usuários de exemplo, solta do `main.py`. |
| `backend/package-lock.json` | lockfile npm vazio dentro do backend Python. |
| `backend/reports/fonts/DejaVuSans.ttf` e `DejaVuSans-Bold.ttf` | fontes no repositório sem referência no gerador, que procura fontes do sistema. |
| `zen-engine`, `pandas`, `openpyxl`, `pyarrow` | dependências da etapa de aplicar regra em base. O processo da aplicação não as importa. O teste ao vivo ficou no WASM do editor, no frontend. |
| Rota `.../f/*` (`LegacyFolderRedirect` em `App.tsx`) | ainda redireciona URL antiga de pasta para a lista. É compatibilidade, não peso de runtime. Pode sair quando não houver link antigo em uso. |

`LoginPage` com formulário livre não é resto morto: é o caminho ativo enquanto `VITE_ZITADEL_AUTHORITY` e `VITE_ZITADEL_CLIENT_ID` estão vazios. O cliente Zitadel (`@zitadel/react`, `/callback`) está integrado e só liga com essas variáveis. Entra no bundle mesmo desligado.

Documentos duplicados em `_implementacoes/impl_03/`, `_implementacoes/done/` e `_implementacoes/features/` não afetam o site.

---

## Paginação de regras e de histórico

A lista de regras não transporta o grafo. O custo de 5 ou 10 cartões é o desenho da página e os quatro pedidos descritos acima. Fatiar isso no servidor acrescenta estado de página e não tira a ida às tags.

Estimativa do JSON da lista, com pacote e equipe repetidos em cada item (nome curto, descrição de uma linha): cerca de 0,6 a 1 KB por regra.

| Regras no pacote | Lista | O que o usuário sente | Paginação |
| --- | --- | --- | --- |
| 5 | ~5 KB, uma tela | a espera é o GitHub de versões e, na primeira vez, o catálogo | não vale |
| 10 | ~10 KB, uma tela ou pouco scroll | igual | não vale |
| 50 | ~50 KB, scroll confortável, dezenas de botões por cartão | a rede continua barata; categorias em pasta já filtram no cliente | opcional, só por conforto de scroll. Fatiar no servidor não acelera |
| 200 | ~150–250 KB | o navegador monta ~200 cartões com vários botões; o menu lateral, se o pacote for expandido, monta outros 200 links; o PDF de "todas" faz até 200 blobs em série; o histórico da versão atual pode ter 200 linhas ou mais numa tabela só | sim, no cliente (ou virtualização), página de 25 a 50. O servidor já tem a lista na memória: um `limit`/`offset` só enxuga o JSON, não o trabalho pesado |

Conclusão para regras: até 50, o ganho está em parar de bloquear a lista na consulta de tags, em cachear a página ao voltar do editor e em mandar o pacote uma vez só, fora do array. A partir de 200, paginação ou virtualização na lista melhora scroll e memória do DOM. Paginação no servidor passa a importar se um dia a lista passar a incluir o JDM. Hoje não inclui.

Histórico: o backend devolve o `changelog.json` inteiro, agrupado. A tela já pagina grupos (`PAGE_SIZE = 4`). Isso ajuda quando há muitas versões publicadas. Não ajuda o caso de 200 regras ainda não publicadas: um único grupo contém todas as criações e edições, e a tabela mostra todas.

| Cenário | Histórico | Recomendação |
| --- | --- | --- |
| 5 ou 10 regras, poucas edições | cabe numa tela | manter como está |
| 50 regras, várias edições por regra | dezenas ou poucas centenas de linhas no grupo aberto | paginar ou virtualizar as linhas do grupo, além dos grupos |
| 200 regras ao longo do tempo | o blob do changelog cresce a cada save; a primeira abertura baixa o arquivo todo; as seguintes acertam o cache pela SHA | a paginação de grupos continua útil; as linhas do grupo aberto precisam de página própria (por exemplo 30). Fatiar no servidor só se o `changelog.json` passar de algumas centenas de quilobytes, porque o custo recorrente deixa de ser a rede e passa a ser a tabela no DOM |

Busca e filtro de versão hoje percorrem o array já baixado. Isso é o desenho certo enquanto o arquivo couber numa resposta. Paginar no servidor obriga a busca a ir junto, senão o filtro mente.

---

## Segurança: URL direta e permissão

Há duas portas. A interface e a API não se protegem da mesma forma.

### Interface (digitar o caminho no navegador)

`AuthGuard` envolve as rotas internas. Sem objeto de sessão no `sessionStorage`, qualquer caminho (`/teams`, `/teams/outra-equipe/...`, `/reports`, `/settings`, `/ajuda`) cai em `/login`. A rota `*` manda para `/teams`, que passa de novo pelo mesmo guarda.

Essa barreira confere presença de sessão, não permissão. A sessão nasce em `loginDev`: nome, e-mail, equipe e a caixa "Administrador do sistema" são o que o visitante digitar. Não há senha. Gravado isso, a pessoa abre qualquer URL.

`usePermissions` esconde botões quando `user.equipe` difere da equipe da URL e `user.admin` é falso. Isso é renderização. A página da outra equipe, o editor em modo leitura, o histórico e o relatório abrem do mesmo jeito. `/settings` redireciona quem não marcou admin; marcando a caixa, a página abre. Ela ainda não tem ações administrativas.

Conclusão para a interface hoje: o link direto não abre conteúdo anônimo, porque o guarda exige o formulário. O formulário concede a identidade que a pessoa quiser, inclusive admin. Não existe permissão de verdade.

Com Zitadel configurado, o formulário some e o guarda passa a exigir o usuário OIDC. Aí a interface deixa de aceitar sessão inventada. A API, abaixo, continua aberta.

### API

Nenhum endpoint usa o cabeçalho `Authorization`. O frontend envia `Bearer` quando há token; `backend/main.py` ignora. `GET /me` responde 501.

Leitura (`/teams`, regras, JDM, changelog, PDF) responde a qualquer cliente que alcance a porta, sem sessão. Escrita (criar pacote, salvar regra, desativar, publicar, categorias) exige um objeto `actor` no JSON. `assert_member` aceita o pedido se `actor.admin` for verdadeiro ou se `actor.equipe` for o nome da equipe da URL. Os dois campos vêm do navegador, ou de um `curl`. Não há assinatura.

Efeito prático: conhecer a URL do backend basta para ler todas as regras e para gravar em qualquer equipe. O commit no GitHub sai com o nome e o e-mail desse `actor`, autenticado pelo `GH_TOKEN` do servidor. O token é de aplicação, com poder de escrita no repositório de regras. Quem fala com a API escreve no repo em nome de quem quiser.

Outros pontos do mesmo tema:

- CORS não é controle de acesso. Mesmo restringindo a origem do browser, `curl` e outro backend passam. Além disso a lista atual não inclui o domínio do EasyPanel.
- Não há limite de taxa. PDF e reload do GitHub podem ser disparados em loop.
- Nomes de equipe e pacote entram no caminho `rules/{equipe}/{pacote}` sem uma allowlist além do que já existe no catálogo para rotas de leitura. A criação valida o nome do pacote. O ator continua forjável.
- O JDM e o PDF saem para qualquer chamador. Relatório é dado funcional das regras, não só metadado.
- Segredos (`GH_TOKEN`, `SOURCE_REPO`) ficam no ambiente do backend, o que é o lugar certo. Variáveis `VITE_*` vão para o JavaScript público: client id do Zitadel pode; segredo de OAuth não pode.

O que falta para a URL direta respeitar permissão: validar o token na API em toda rota, recusar o `actor` enviado pelo cliente e preencher autor e equipe a partir do token. O guarda do React continua útil para a experiência, e deixa de ser a trava.

---

## GitHub como login, no lugar do Zitadel, hospedando no EasyPanel

Sim. Dá para autenticar com a conta GitHub, limitar a quem pertence à organização dona do repositório, mapear times dessa organização para as equipes do catálogo e usar nome e e-mail verificados como autor do commit. O EasyPanel entra como hospedagem e como cofre das variáveis. Ele não faz login sozinho.

### O que o GitHub cobre bem

- **Quem é a pessoa.** OAuth App ou GitHub App, fluxo Authorization Code no backend. O callback é `https://<domínio-do-easypanel>/callback` (ou um caminho `/api/auth/callback`). No painel do GitHub, a URL de callback tem de ser exatamente essa, em HTTPS.
- **Só a organização.** Depois do token do usuário, `GET /user/memberships/orgs/{org}` (ou a filiação via GitHub App). Quem não for membro da organização dona do repo recebe 403. Isso impede que qualquer conta GitHub do mundo entre.
- **Equipe.** Se os times do GitHub tiverem o mesmo nome das pastas `rules/{equipe}`, a API consulta `GET /orgs/{org}/teams/{team}/memberships/{username}` com o token da aplicação. Membro do time edita aquela equipe. Um time "admin" (ou permissão de owner da org) cobre o papel de administrador. Chefia, se for um papel distinto de membro, precisa de um time próprio: o GitHub não tem o conceito de chefia do documento de usuários.
- **Commit.** O desenho atual já grava `author` nome e e-mail e usa um token de aplicação para o push. O ajuste é a origem desses campos: perfil GitHub verificado (`name`, `id+login@users.noreply.github.com`, ou o e-mail público), nunca o JSON do browser. O commit continua assinado pelo token da aplicação, e a autoria fica atribuída à pessoa. Isso reaproveita a identidade sem dar ao usuário o `GH_TOKEN`.
- **Escrita de verdade com a conta da pessoa.** Em vez do token da aplicação, o commit usaria o token OAuth dela, com permissão de conteúdo no repositório. Aí o GitHub recusa quem não é colaborador. O escopo `repo` de um OAuth App clássico é largo (todos os repositórios da pessoa). Um GitHub App instalado na organização, com permissão só de contents e metadata nesse repositório, é o recorte menor. Para atribuir o autor, o App ainda pode setar o autor com os dados do login e commitar com o installation token. As duas variantes funcionam; a do installation token evita guardar token de usuário com poder de escrita.

### O que o GitHub não cobre

- Pessoa sem conta GitHub na organização não entra. Zitadel foi escolhido no `docs/after_zendt/03_usuarios.md` justamente para identidade institucional sem depender do GitHub.
- Papéis finos (chefia cria usuário, admin realoca equipe) não existem prontos. Times da organização dão membro/mantenedor. Cadastro de servidor novo continua um passo manual no GitHub, ou some, se a organização já for a fonte.
- O frontend sozinho, com o botão "Login with GitHub" e o token guardado no `sessionStorage`, repete o furo atual se a API não validar esse token.

### EasyPanel

- Dois serviços (estático do `vite build` e uvicorn) precisam de uma origem só, ou de CORS explícito com o domínio público. O caminho que combina com o código atual é o proxy: o site em `https://catalogo.exemplo` e `/api` encaminhado ao backend. Sem isso o build de produção chama `/api` no servidor de arquivos estáticos e não acha a API.
- Variáveis no serviço do backend: `GH_TOKEN` ou as credenciais do GitHub App (`GITHUB_APP_ID`, chave privada, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`), `SOURCE_REPO`, `GITHUB_ORG`, segredo de sessão. Client secret nunca em variável `VITE_`.
- O callback OAuth tem de ser a URL pública do EasyPanel, não `localhost`.
- Cookie de sessão `Secure`, `HttpOnly`, `SameSite=Lax`, no domínio do painel. Aí o JavaScript deixa de ser o lugar onde a identidade mora, e colar um JSON no `sessionStorage` deixa de abrir `/settings`.
- O `GH_TOKEN` atual, se for um personal access token de uma pessoa, continua sendo a chave do repositório. No EasyPanel ele fica só no ambiente do backend. Rotacionar esse token invalida a escrita até atualizar a variável e reiniciar o serviço.

### Caminho curto se a prioridade for fechar o acesso

Um proxy de autenticação (oauth2-proxy ou o middleware do próprio proxy do EasyPanel, se estiver disponível no plano) na frente dos dois serviços, provedor GitHub, organização obrigatória, protege a interface e a API sem implementar OIDC dentro do FastAPI. A autorização por equipe continua no backend: o proxy responde "esta pessoa é da org"; `assert_member` precisa do time, lido da API do GitHub ou de um claim, e não do corpo do POST.

Trocar o Zitadel pelo GitHub no código que já existe (`AuthContext`, `/callback`) também funciona. O arquivo já isola o provedor. O buraco a fechar é o mesmo nos dois desenhos: a API precisa recusar pedido sem identidade verificada, e o autor do commit precisa sair dessa identidade.
