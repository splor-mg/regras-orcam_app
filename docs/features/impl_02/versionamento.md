!DENTRO DO PACOTE

Formato da versão: `vX.Y.ZZ`
- X = major (primeiro dígito) — só por trigger manual
- Y = minor (dígito do meio)
- ZZ = patch (dois dígitos)

EX --> Estamos em: v0.1.01

**Ações que geram versões**
1. Criação de Regra: sobe o dígito do meio → v0.2.00
2. Exclusão (inativação) de regra: sobe o dígito do meio → v0.2.00
3. Edição de regra: pergunta ao usuário no momento de salvar se a alteração é "importante"
   - se sim → sobe o patch → v0.1.02
   - se não → não eleva versão

**Ações que não geram versões**
Movimentação da regra (mudança para outra subpasta)
Exclusão de subpasta (movimentação em lote)
        - excluir a pasta E as regras (move todas as regras para a principal e as deixa inativas)
        - excluir somente a pasta (move todas as regras para a principal e as mantem ativas)

**Botão "Gerar Nova Versão"** (página do histórico)

O primeiro dígito (major) só é modificado por esse trigger manual.

Se **não** há commits aguardando release:
```
Não há alterações desde a última versão. Deseja marcar uma mudança significativa (subir versão para x.0.00)?

[Subir versão]  [Cancelar]
```

Se **há** commits aguardando release, os commits que serão reunidos naquela versão aparecem na tabela e em seguida vêm as opções (só pode selecionar uma):
```
| Data | Autor | Tipo | Alvo | Descrição |
| ---- | ---- | ---- | ---- | ---- |
| 01/10/2026 | David X | xxxx | xxxx | xxxx |
| 28/09/2026 | Ana Maria | xxxx | xxx | xxxx |

[ ] breaking change: subir versão para x.0.00
[ ] subir versão para x.x.xx

[Subir versão]  [Cancelar]
```
- a primeira opção sobe o major (resetando minor e patch → x.0.00)
- a segunda opção sobe o patch → x.x.xx
- o botão "Subir versão" só habilita após selecionar uma opção

**as alterações ocorridas são os commits desde (após) a última tag publicada até o momento
**todas as mensagens e afins aparecem em caixa pop-up
