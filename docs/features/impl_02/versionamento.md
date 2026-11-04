!DENTRO DO PACOTE

EX --> Estamos em: v0.1.01

**Ações que geram versões**
1. Criação de Regra: v1.0.00
2. Exclusão (inativação) de regra: v0.2.00
3. Edição de regra: uma pergunta é feita ao usuário no momento de salvar para tentar identificar se é uma alteração "importante" (que levaria a uma elevação de versão para v0.1.02) ou pequenos ajustes (o que não elevaria versão)

**Ações que não geram versões**
Movimentação da regra (mudança para outra subpasta)
Exclusão de subpasta (movimentação em lote)
        - excluir a pasta E as regras (move todas as regras para a principal e as deixa inativas)
        - excluir somente a pasta (move todas as regras para a principal e as mantem ativas)

Existirá também um botão na página do pacote chamado "Gerar Nova Versão", que verifica se há pelo menos 1 commit desde a última tag:
- caso não, aparece a mensagem "Não é possível gerar nova versão: não há alterações desde a última versão publicada"
- caso sim, faz a dupla confirmação, mostrando os commits que serão englobados nessa nova versão. Ex:

```
Deseja confirmar a geração da versão v0.1.02?
Alterações ocorridas:
| Data | Autor | Tipo | Alvo | Descrição |
| ----| ---- | ---- | ---- | ---- |
| 01/10/2026 | David X | xxxx | xxxx | xxxx |
| 28/09/2026 | Ana Maria | xxxx | xxx | xxxx |
```

**as alterações ocorridas são os commits desde (após) a última tag publicada até o momento
**todas as mensagens e afins aparecem em caixa pop-up