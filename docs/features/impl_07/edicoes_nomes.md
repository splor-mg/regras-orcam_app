# Edição de nomes e descrições

Dá para editar equipe, pacote e regra sem recarregar a página inteira. Equipe e pacote aceitam nome e descrição. Regra só tem nome: não existe descrição gravada para ela.

O botão aparece só em item ativo. Equipe inativa, pacote inativo ou regra inativa precisam ser reativados antes. Equipe só o administrador edita. Pacote e regra, quem é membro de uma equipe ativa. A regra ainda precisa estar na versão atual, com a equipe e o pacote ativos.

Cancelar sem mudança fecha o formulário. Se o nome ou a descrição mudaram, aparece a confirmação "Descartar alterações", com o botão "Descartar e voltar".

## O que o nome é no repositório

O nome da equipe é a pasta `rules/{equipe}/` e a chave dela em `rules/_meta.json`. O nome do pacote é a pasta `rules/{equipe}/{pacote}/` e a chave dele no `_meta.json` da equipe. O nome da regra é o arquivo `{regra}.json` dentro do pacote. No changelog o alvo é esse nome, sem o `.json`.

Renomear troca o caminho num único commit. Os arquivos saem do caminho antigo e passam a existir no caminho novo, apontando para o mesmo conteúdo que já estava no Git. O JSON da regra não é reenviado. Só a descrição muda o `_meta` e não mexe em pasta.

Renomear a equipe também atualiza `rules/_acessos.json`, para o acesso continuar ligado ao nome novo. Quem fez a troca vê o nome novo na própria sessão. As outras sessões abertas continuam com o nome antigo até um novo login.

A descrição fica no metadado, com no máximo 300 caracteres. Nome de equipe e de pacote aceita letras, números, ponto, hífen e sublinhado. Nome de regra aceita letras, números, hífen e sublinhado, e não pode ser `_meta` nem `changelog`.

## Decisões

- Nomes antigos ficam guardados em `nomes_anteriores`, do mais antigo para o mais recente. A lista de versões e a abertura de uma versão publicada usam a pasta que existia naquela versão. A tag no Git continua `{pacote}/vX.Y.ZZ`, mesmo que o pacote já tenha outro nome.
- Um nome antigo continua reservado. Outra equipe ou outro pacote não pode adotá-lo. O próprio item pode voltar para um nome que já foi dele: esse nome sai da lista e o nome que está sendo deixado entra no lugar.
- O nome do pacote é único no repositório inteiro, porque a tag não traz a equipe.
- Se outra regra chama a regra renomeada num nó de decisão (`decisionNode`, campo `content.key`), essa chave é atualizada no mesmo commit. Isso não gera entrada extra no changelog.
- Se a regra tinha etiqueta, a chave em `etiqueta_regra` acompanha o nome novo.
- Só item ativo pode ser editado.

## Versões

Equipe e pacote não publicam versão. Mudar nome ou descrição deles é só um commit no repositório.

Regra publica automaticamente um patch, no mesmo formato das outras versões: `vX.Y.ZZ`. Exemplo: de `v1.0.00` vai para `v1.0.01`. A tag fica `{pacote}/v1.0.01`.

A entrada no `changelog.json` usa os mesmos campos das outras:

- tipo: `Alteração de Nome`
- alvo: nome novo da regra
- descrição: `Alteração nome da regra de nome_antigo para nome_novo`
- versão: o patch que acabou de sair

Publicar esse patch carimba também as entradas do changelog que ainda estavam sem versão, do mesmo jeito que uma edição de regra marcada como importante.

## O que muda na tela e no histórico

A lista em memória é ajustada no momento do commit. Não há recarga da página nem novo download dos arquivos que não mudaram de conteúdo. A tela invalida só as consultas da equipe, do pacote ou da regra afetados.

As versões já publicadas continuam na lista do pacote atual. Abrir uma delas procura a pasta com o nome da equipe e do pacote daquela época. O histórico da equipe ou do pacote antigo deixa de ser consultado pelo nome que saiu de uso.
