# Conferência dos números — Radar de Pará de Minas

Data: 2026-12-10. Coleta da API pública do SAPL às 14h36 (-03),
302 requisições paginadas.

## O que bate

- **Vereadores e sessões:** 17 mandatos na 43ª legislatura e 89 sessões,
  iguais aos totais devolvidos pela própria API.
- **Matérias 2025+2026:** 2.890 (2025) + 1.770 (2026) = 4.660, iguais aos
  totais da API por ano. Dessas, 3.328 têm ao menos um dos 17 vereadores
  como autor e são as propostas exibidas no site.
- **Propostas por vereador (conferência independente):** para cada um dos
  17, o total do site foi comparado com uma nova consulta à API filtrando
  por autor e ano (`materialegislativa/?autores=<id>&ano=<ano>`).
  **Bateu nos 17 de 17** (ex.: Geraldinho Cuíca 251, Camila Mão Amiga 282,
  Toninho Gladstone 346). Registro em `dados/conferencia-autores.json`.
- **Presença contra o resumo oficial da sessão (PDF do SAPL):**
  - Sessão 357 (35ª Ordinária, 13/10/2026): lista oficial com 15 nomes;
    a API devolve exatamente os mesmos 15.
  - Sessão 296 (20ª Ordinária, 03/06/2025): lista oficial com 16 nomes,
    sem Geraldinho Cuíca; a API devolve os mesmos 16, e há justificativa
    de ausência registrada para ele nessa sessão.
- **Geraldinho Cuíca contra o passo 1:** 251 propostas, presença 88/89,
  666 votos nominais (Sim 655, Não 10, Não Votou 1) — idêntico ao teste
  inicial feito antes da coleta completa.
- **Sessões sem lista de presença:** nenhuma das 89. A régua de presença
  usa as 89 sessões; se uma sessão futura vier sem lista, ela sai da
  régua automaticamente (dado ausente não é falta).

## O que não bate / divergências explicadas

- **Presença na sessão ≠ presença na Ordem do Dia.** Ex.: Geraldinho
  88/89 na sessão e 85/89 na Ordem do Dia. O site declara a régua
  principal (lista da sessão) e mostra a da Ordem do Dia ao lado.
- **Votos nominais muito menores de dois vereadores:** Délio Alves 549
  e Geraldinho Cuíca 666, contra ~850–990 dos demais. Nos resumos
  oficiais conferidos, Délio era o presidente em 2025 e Geraldinho é o
  presidente em 2026 — presidente vota menos (em geral só em casos
  específicos). O site **não** afirma o motivo; só mostra o número e
  avisa que votação simbólica/em bloco pode não gerar voto individual.
- **Soma das propostas dos vereadores (3.367) > propostas únicas
  (3.328):** 12 propostas têm mais de um dos 17 como autor e contam
  para cada autor. Declarado no site.

## Estimativas e não confirmados (declarados no site)

- **Grupos de propostas** (melhoria 1.971, homenagens 482, cobranças 163,
  propostas de lei 120, outros 592): classificação nossa por regra única
  sobre tipo oficial + ementa (`classificacao.md`). Pode errar em
  proposta que mistura assuntos; o texto oficial está em cada item.
  Amostras de cada grupo foram lidas e a regra foi ajustada uma vez
  (título de cidadania/honra ao mérito/dia municipal saíram de
  "propostas de lei" para "homenagens").
- **Busca por bairro/rua e pedidos repetidos** (118 combinações
  local+serviço com 3+ pedidos; topo: limpeza/roçagem no bairro
  Recanto da Lagoa, 23 pedidos): leem o texto da ementa, pois bairro/rua
  não é campo estruturado no SAPL. Pode juntar lugares homônimos ou
  perder pedido que cita o lugar de outro jeito. O site avisa que
  pedido repetido não prova que a Prefeitura ignorou.
- **Ausência sem justificativa localizada:** Lucas Arquiteto 2,
  Marcílio 2, Niltinho do São Cristóvão 1, Vinícius Alves 1; os demais,
  zero. "Sem justificativa localizada nos dados" não prova falta
  injustificada — pode haver justificativa fora do campo consultado.
  O texto/tipo da justificativa não é exibido (rótulo do tipo não veio
  pela API).
- **Primeiro autor** não é exibido: a lista de autores vem de cada
  matéria, sem marcar quem é o primeiro.
- **Situação da proposta** (aprovada/arquivada) não é exibida: o campo
  de resultado vem vazio na API e exigiria cruzar tramitação e votação.
- **Contato:** nenhum telefone/e-mail é publicado; os campos de contato
  do cadastro foram removidos já na coleta.

## Publicação

A publicação foi autorizada em 2026-12-10, após conferência das
opções de privacidade de e-mail da conta do GitHub. O site é
publicado pelo GitHub Actions, com a trava de validação descrita no
`README.md`: coleta estranha não substitui a última versão boa.
