import { Navigate, Link, useNavigate, useParams } from 'react-router'
import { PageHeader, PageShell } from '../components/PageHeader'
import { IconChevron } from '../components/icons'
import { paths } from '../paths'
import './HelpPage.css'

type HelpLink = {
  href: string
  label: string
}

type HelpSection = {
  id: string
  title: string
  summary: string
  paragraphs: string[]
  links: HelpLink[]
}

const SECTIONS: HelpSection[] = [
  {
    id: 'catalogo',
    title: 'Usar o catálogo',
    summary: 'Equipes, pacotes, regras e o menu lateral.',
    paragraphs: [
      'O catálogo organiza o conteúdo em três níveis: equipe, pacote e regra. Na página inicial, escolha uma equipe para ver os pacotes dela. Dentro de um pacote, a lista mostra as regras da versão selecionada.',
      'A versão atual (aguardando release) reúne o trabalho em andamento. As demais versões são publicações anteriores e servem para consulta: nelas não é possível criar, editar ou excluir regras.',
      'O ícone de menu, à esquerda do título na barra superior, abre e fecha o painel lateral. A seta ao lado de uma equipe mostra os pacotes ativos; a seta do pacote mostra as regras da versão atual (aguardando release). Se não houver nada para listar, aparece "Equipe vazia" ou "Pacote vazio".',
    ],
    links: [],
  },
  {
    id: 'pacotes',
    title: 'Pacotes, versões e relatórios',
    summary: 'Criar pacotes, publicar uma versão e gerar PDF.',
    paragraphs: [
      'Quem faz parte da equipe, e também o administrador do sistema, pode criar um pacote em "Criar novo pacote". Desativar um pacote tira ele da lista principal e o deixa congelado: as regras e o histórico continuam visíveis, mas não é possível criar ou editar regras, alterar etiquetas, publicar versão ou gerar relatório até reativá-lo. O interruptor de inativos mostra esses pacotes de novo. Se o pacote ainda não tiver regras, a desativação apaga a pasta no repositório.',
      '"Gerar relatório" produz um PDF de uma ou mais regras do pacote na versão escolhida. O ano começa em Todos; escolhendo um ano, de 2002 até o ano corrente, o PDF mostra só a regra vigente nele. O mesmo caminho existe na página de relatórios, acessível a partir desses botões.',
      'Em "Visualizar Histórico" dá para pesquisar alterações por data, autor, descrição ou versão. Com permissão de edição na versão atual (aguardando release), "Gerar Nova Versão" publica o que está em andamento e passa a aparecer como uma versão numerada.',
      'Abaixo do nome do pacote fica a descrição. O botão de link ao lado do nome, com a dica "ver link", mostra o endereço da pasta desse pacote no GitHub. Esse endereço é o source usado no zendt para aplicar as regras.',
    ],
    links: [],
  },
  {
    id: 'regras',
    title: 'Regras e etiquetas',
    summary: 'Incluir, organizar e consultar as regras de um pacote.',
    paragraphs: [
      'Na versão atual (aguardando release) de um pacote ativo, "Nova regra" abre o editor. Cada regra pode ser visualizada, editada, etiquetada ou excluída, de acordo com a permissão da sua conta. Essas ações ficam no cartão da regra. Excluir apaga o arquivo da regra no repositório. Se outra regra do pacote ainda aponta para ela num decision node, a exclusão é recusada até que essa referência seja alterada ou removida. Em um pacote inativo, a lista serve só para consulta.',
      'As etiquetas aparecem de duas formas, alternadas pelos ícones ao lado do título: bandeiras coloridas junto do nome, ou pastas. A escolha fica gravada neste navegador. Dentro de uma pasta, o caminho no topo volta para a lista de etiquetas do pacote.',
    ],
    links: [],
  },
  {
    id: 'editor',
    title: 'Criar uma regra',
    summary: 'O editor visual e os tutoriais do GoRules.',
    paragraphs: [
      'O editor desenha a regra como um grafo JDM, o formato usado pelo GoRules. Arraste um nó da paleta para a tela e ligue a saída de um nó à entrada de outro. O fluxo segue da esquerda para a direita: um nó de entrada, nós de processamento e, se fizer sentido, um nó de saída.',
      'Tabelas de decisão servem para várias condições e resultados. Expressões calculam ou reorganizam dados. Funções entram quando a lógica não cabe numa tabela. O nó decision deste catálogo aponta para outra regra do mesmo pacote; a referência usa o nome dessa regra.',
      '"Salvar" grava o desenho na versão atual (aguardando release). Para olhar a regra sem alterar, abra-a em visualização. A descrição da regra é opcional: na criação, "campo opcional" aparece dentro da caixa enquanto ela estiver vazia. Na página da regra, o texto fica logo abaixo do nome. No modo de edição, o lápis ao lado abre a caixa; um clique fora a fecha, e "Salvar" grava a alteração. Sem descrição, a edição mostra "Regra sem descrição" e a visualização não mostra texto. Abaixo do grafo fica a seção Anotações, para contexto legal, explicações e observações longas. No modo de edição dá para aplicar negrito, itálico, sublinhado e destaque colorido. "Salvar" grava as anotações junto com a regra. Os tutoriais abaixo são do GoRules e explicam o editor, a linguagem das expressões e alguns modelos prontos.',
    ],
    links: [
      {
        href: 'https://docs.gorules.io/learn/getting-started/what-is-gorules',
        label: 'O que é o GoRules',
      },
      {
        href: 'https://docs.gorules.io/learn/getting-started/key-concepts',
        label: 'Conceitos: grafos, tabelas, expressões e funções',
      },
      {
        href: 'https://docs.gorules.io/learn/getting-started/first-rule',
        label: 'Criar a primeira regra',
      },
      {
        href: 'https://docs.gorules.io/learn/authoring/decision-graphs',
        label: 'Como usar o grafo de decisão',
      },
      {
        href: 'https://docs.gorules.io/learn/authoring/decision-tables',
        label: 'Montar tabelas de decisão',
      },
      {
        href: 'https://docs.gorules.io/learn/zen-language/syntax',
        label: 'Sintaxe da linguagem de expressões ZEN',
      },
      {
        href: 'https://docs.gorules.io/learn/tutorials/eligibility',
        label: 'Tutorial: regras de elegibilidade',
      },
    ],
  },
]

export function HelpPage() {
  const { sectionId } = useParams()
  const navigate = useNavigate()
  const section = SECTIONS.find((item) => item.id === sectionId)

  if (sectionId && !section) {
    return <Navigate to={paths.help} replace />
  }

  if (!section) {
    return (
      <PageShell>
        <PageHeader
          title="Ajuda"
          subtitle="Tutoriais e referências para usar o catálogo e criar regras."
        />
        <nav aria-label="Seções de ajuda">
          <ul className="help-menu">
            {SECTIONS.map((item) => (
              <li key={item.id}>
                <Link to={paths.helpSection(item.id)} className="help-menu-link">
                  <span className="help-menu-copy">
                    <strong>{item.title}</strong>
                    <span>{item.summary}</span>
                  </span>
                  <IconChevron size={16} />
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </PageShell>
    )
  }

  return (
    <PageShell>
      <PageHeader title={section.title} onBack={() => navigate(paths.help)} />
      <article className="help-article">
        {section.paragraphs.map((paragraph) => (
          <p key={paragraph}>{paragraph}</p>
        ))}
        {section.links.length > 0 ? (
          <>
            <p>Estes materiais abrem em outro site.</p>
            <ul className="help-links">
              {section.links.map((link) => (
                <li key={link.href}>
                  <a href={link.href} target="_blank" rel="noreferrer">
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </>
        ) : null}
      </article>
    </PageShell>
  )
}
