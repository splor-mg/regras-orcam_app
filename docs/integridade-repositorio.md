# Integridade do repositório de regras

O aplicativo não tem banco. A versão atual é a ponta da branch padrão de `SOURCE_REPO`. O GitHub App grava direto nessa branch. Uma pessoa que edita o Git precisa deixar a árvore no mesmo contrato.

O repositório de regras carrega o verificador. O CI deste aplicativo não clona aquele repositório, e o CI das regras não clona este.

| Ambiente | Repositório | Verificador |
| --- | --- | --- |
| Homologação | [splor-mg/regras_teste_novo](https://github.com/splor-mg/regras_teste_novo) | `scripts/verificar_integridade.py` e o workflow `integridade` |
| Produção | [splor-mg/regras_orcamentarias_splor](https://github.com/splor-mg/regras_orcamentarias_splor) | o mesmo conteúdo, copiado quando o primeiro catálogo existir |

O contrato que o script espelha está em `docs/HUMAN_guide/06-integridade.md` no repositório de regras, e em [INICIALIZACAO/docs/HUMAN_guide/06-integridade.md](../INICIALIZACAO/docs/HUMAN_guide/06-integridade.md) neste repositório. A escrita em `backend/load/mutations.py` continua rígida. A leitura continua frouxa: o verificador cobre o que a API ainda abre e o que o `zendt` não recupera, em especial `decisionNode` órfão, JSON de regra que não é objeto e changelog com `version` sem tag.

Não entram nessa suíte: executar o grafo no `zendt`, o schema GoRules completo, nem o `pytest` / Vitest deste aplicativo.
