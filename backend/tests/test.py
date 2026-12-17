import os

import pytest

from load import (
    load_package_rules,
    load_packages,
    load_repo,
    load_rules,
    load_teams,
)

REPO = 'https://github.com/splor-mg/regras_teste.git'


def _estado(ativo: bool) -> str:
    if ativo:
        return 'ativa'
    return 'inativa'


def mostrar_loads() -> None:
    tree = load_repo(REPO)['tree']
    equipes = load_teams(tree)
    pacotes = load_packages(tree, equipes)
    regras = load_rules(tree, pacotes)

    print('EQUIPES')
    for equipe in equipes:
        print(f'  {equipe.nome} [{_estado(equipe.ativa)}]')
        print(f'    {equipe.descricao}')

    print('\nPACOTES')
    for pacote in pacotes:
        versao = pacote.latest_version or 'sem tag'
        print(
            f'  {pacote.equipe.nome}/{pacote.nome} '
            f'[{_estado(pacote.ativa)}] versao {versao}'
        )
        print(f'    {pacote.descricao}')

    print('\nREGRAS')
    for pacote in pacotes:
        do_pacote = [
            regra for regra in regras if regra.pacote.nome == pacote.nome
        ]
        print(f'  {pacote.nome} ({len(do_pacote)})')
        for regra in do_pacote:
            print(f'    {regra.nome} [{_estado(regra.ativa)}] {regra.sha[:7]}')

    print('\nVERSAO DE UM PACOTE')
    relatorios = next(
        pacote for pacote in pacotes if pacote.nome == 'relatorios'
    )
    try:
        antigas = load_package_rules(tree, relatorios, 'v0.0.1')
    except (RuntimeError, ValueError):
        print('  relatorios v0.0.1: tag ainda não existe neste repositório')
    else:
        print(f'  relatorios v0.0.1: {len(antigas)} regras')
        for regra in antigas:
            print(f'    {regra.nome} [{_estado(regra.ativa)}]')


@pytest.mark.skipif(
    os.environ.get('RUN_LIVE_LOADS') != '1',
    reason='Consulta o GitHub. Defina RUN_LIVE_LOADS=1 para executar.',
)
def test_loads() -> None:
    mostrar_loads()


if __name__ == '__main__':
    mostrar_loads()
