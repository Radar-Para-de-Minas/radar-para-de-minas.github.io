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

## Sessões, agenda e atividade registrada — 2026-12-11

Coleta nova da API do SAPL em 2026-12-11 às 09h13 (-03), 337
requisições na coleta principal, mais a busca de itens de pauta
sessão a sessão (178 requisições) e de comissões (6).

- **Totais:** 89 sessões, 1.062 itens de Ordem do Dia, 0 itens de
  expediente, 996 registros de votação, 14.931 votos nominais,
  85 atas publicadas, 88 vídeos, 118 reuniões de comissões desde
  2025 (116 com pauta em PDF, 115 com ata em PDF), 98 participações
  em comissões desde 2025. Nenhuma sessão futura e nenhuma reunião
  de comissão futura cadastradas no SAPL na conferência.
- **Armadilha da paginação global (corrigida):** a listagem global
  de `sessao/ordemdia/` ordena por `numero_ordem`, com muitos
  empates, e devolveu 1.062 linhas com só 999 ids únicos — duplicados
  e omissões entre páginas (faltava, por exemplo, o item 2 da sessão
  365). A coleta passou a buscar os itens sessão a sessão; resultado:
  1.062 itens, 1.062 ids únicos. Os demais conjuntos foram conferidos
  por id único e não apresentaram duplicados.
- **Sessão 365 (43ª Ordinária, 09/12/2026, 16h–19h37):** 29 itens,
  29 registros, 460 votos nominais, 26 aprovados, 3 rejeitados,
  17 presentes nas duas listas, mesa com 5 integrantes, vídeo
  disponível, ata ainda não publicada. Conferidos item a item:
  PLC 9/2026 aprovado 11×5 (1ª votação) e 12×4 (2ª); Subemenda
  10/2026 rejeitada 8×9; PR 8/2026 rejeitado 7×9; PR 9/2026
  rejeitado 7×8 com 1 abstenção. Bate com a investigação prévia e
  com a recontagem nos dados brutos.
- **Sessão 361 (39ª Ordinária, 10/11/2026):** 8 itens, 7 registros,
  97 votos nominais, 7 aprovados, 1 item sem votação registrada,
  16 presentes nas duas listas, ausência justificada de Lucas
  Arquiteto. Ata extraída com as seções da própria ata (Leitura de
  Correspondências, Leitura de Pareceres, Discussão de Projetos,
  Tribuna Livre, Oradores Inscritos, Votação de Requerimentos,
  Ordem do Dia para a Reunião Seguinte).
- **Atas:** trechos extraídos de 85 das 85 atas publicadas (formatos
  Google Docs, Word e Ghostscript), só com biblioteca padrão.
  Sessões 362–365 ainda sem ata no SAPL. Trecho é fiel e recortado
  pelos títulos da ata; pode ser cortado com “[…]” e a ata resume
  as falas — não é transcrição literal.
- **Comissões:** 9 comissões com membros atuais e/ou reuniões
  (CLJ 50 reuniões, CECE 60, CFOTC 5, CACIT 3; as demais sem reunião
  cadastrada desde 2025), reunião mais recente em 05/11/2026 (CLJ).
  Presença em reunião de comissão não é campo estruturado; não é
  afirmada no site.
- **Agenda de Eventos do site oficial:** sem API/RSS/iCal; em
  2026-12-11 o site oficial respondeu 502. Decisão: apenas ligar,
  sem coleta HTML frágil. Audiências públicas no SAPL paradas em 2018.
- **Atividade registrada (conferência de um vereador):** Geraldinho
  Cuíca — 538 registros na linha do tempo: 251 propostas, 89 sessões
  (88 presente, 1 ausência justificada), 76 sessões com votos
  nominais agrupados (666 votos no total), 70 seções de ata com fala
  registrada, 3 participações em comissões e 49 reuniões cadastradas
  das comissões de que faz parte no período. Bate com a recontagem
  independente nos dados brutos e nos JSON gerados. Rótulo exibido:
  não é a agenda completa do vereador.
- **Validação:** `validar.py` aprovou a nova versão contra a anterior
  (17 vereadores, 3.328 propostas, 89 sessões, 14.931 votos; itens
  1.062, registros 996) e o site foi testado localmente (lista,
  detalhe das sessões 365/361, agenda, ficha, atividade, busca por
  bairro/rua e pedidos repetidos). Nada foi publicado nesta etapa.

## Dados vivos e SAPL por dentro — 2026-12-11

Coleta completa em 2026-12-11 (570 requisições), processamento e
validação locais aprovados contra a versão anterior. Nada publicado
nesta etapa.

- **Matérias:** 4.660 de 2025-2026 (1.332 sem vereador como autor,
  135 do Executivo Municipal), 3.063 registros de tramitação desde
  2025, 748 documentos acessórios, 2.673 com texto integral,
  614 pareceres-matéria ligados por referência única na ementa
  (vínculo inferido e marcado) e 151 sem vínculo confiável.
- **Situação:** derivada do último registro de tramitação (3.061
  matérias), da última votação em sessão (568) ou sem registro
  (1.031). O campo de resultado da matéria vem vazio do SAPL e o
  status oficial "aguardando resposta do Executivo" não é usado
  desde 2025: os 2.523 requerimentos marcados são inferência nossa
  (aprovado + encaminhado a órgão do Executivo + sem registro
  posterior), com ressalva visível de que resposta fora do sistema
  não aparece.
- **Projeto do Executivo conferido de ponta a ponta:** PLO 110/2026
  (matéria 25306) — API confirma 0 tramitações, 2 documentos
  acessórios e 2 itens de pauta; o Radar mostra situação pela última
  votação (aprovado 16×0 duas vezes em 09/12/2026), 2 documentos
  acessórios, 3 pareceres-matéria ligados pela ementa e votos
  nominais por item. Bate com a API.
- **Requerimento aguardando (inferido):** REQ 1025/2026 (matéria
  25340), aprovado e encaminhado à SMGP em 01/12/2026, 10 dias sem
  novo registro na conferência.
- **Perfil conferido:** Camila Mão Amiga — foto oficial, gabinete
  206, profissão, escolaridade, locais de atuação, biografia,
  1.483 votos recebidos e filiação PSDB desde 2025. Sem telefone
  nem e-mail em nenhum JSON publicado (conferido por busca).
- **Bancadas/bloco/comissões:** 3 bancadas da legislatura (PL, PSDB,
  REPUBLICANOS) e bloco Partidos da Minoria, lideranças só como
  texto de 2025 na descrição; finalidade/local/periodicidade das
  comissões exibidos como cadastrados, com "não informado" quando
  vazio.
- **SAPL por dentro (contadores de 11/12/2026):** audiências 1
  registro (13/02/2018, 3.223 dias), leis ordinárias/complementares
  desde 2022: 0, normas desde 2025: 6 atos da Mesa, oradores 27
  registros históricos (último 18/04/2022), frentes/correspondências/
  ocorrências/considerações/retiradas/parecer/relatoria estruturados:
  0, expediente na legislatura: 0, atas 85/89 (sessões 362-365 sem
  ata). Comentário confinado à seção, sem alvo pessoal.

## Diário Oficial — leis e audiências (2026-12-11)

Coleta do Diário Oficial Eletrônico do Município
(diario.parademinas.mg.gov.br), categorias Lei, Errata/Correção/
Retificação relevantes e busca por título (a categoria é falível: já
houve lei publicada como "Portaria" e decreto dentro da categoria
Lei). Backfill 2025-2026: 219 publicações guardadas, 250 registros de
lei antes da dedupe, 4 erratas, 10 audiências. Incremental de teste:
10 requisições, 2 baixadas, ~25s.

- **Leis após dedupe:** 243 (148 de 2025, 95 de 2026). Republicações
  (ex.: Lei 7.102/2025, LC 7.271/2026) e anexos (Lei 7.128/2025) não
  viram lei nova. Errata de renumeração aplicada: a lei publicada
  como 7.121/2025 em 26/06/2025 virou 7.122/2025. Extrato de leis de
  22/08/2026 trouxe 46 leis honoríficas (7.282-7.327) num ato só.
- **Lacunas de numeração sem publicação localizada:** 2025: 7.109,
  7.112, 7.126; 2026: 7.328, 7.329. Registradas no `diario.json`;
  ausência não prova que a lei não exista.
- **Vínculos lei ↔ projeto:** 148 confirmados, 26 prováveis, 69 sem
  vínculo seguro; 30 projetos aprovados aguardando publicação
  localizada. Casos conferidos: LC 7.262/2026 ↔ PLC 4/2026;
  Lei 7.246/2026 ↔ PLO 3/2026; Lei 7.136/2025 ↔ PLO 43/2025;
  Lei 7.135/2025 ↔ PLO 122/2025; Lei 7.128/2025 (LDO) ↔ PLO 36/2025;
  Lei 7.243/2025 (subvenções) ↔ PLO 133/2025 — todos confirmados por
  ementa idêntica/única e cronologia. Leis genéricas idênticas de
  abertura de crédito especial foram ligadas como prováveis pela
  cronologia aprovação→sanção (ex.: PLO 142/2025 aprovado em
  11/11/2025 → Lei 7.225/2025 sancionada em 17/11/2025).
- **Sem vínculo seguro é esperado** em parte dos títulos honoríficos
  de 2025 (projetos não localizados entre as matérias 2025-2026 do
  SAPL) e em leis cuja aprovação registrada é posterior à sanção
  (ex.: Lei 7.104/2025). Conflitos de um-para-um ficam registrados em
  `meta.conflitos` do `diario.json` (4 na conferência), sem forçar
  ligação.
- **Audiências:** 10 convocações localizadas (8 da Câmara, 2 do
  Executivo), nenhuma futura em 2026-12-11. Errata do Edital
  06/2025 aplicada: 16h → 18h em 24/09/2025. Vínculo explícito a
  projeto: PLO 21/2025, PLO 15/2026 e PLC 9/2026.
- **Privacidade:** nenhum e-mail, telefone ou "Publicado por" nos
  JSONs do site; só metadados da lei/audiência e link oficial.

## Mudança de regime de atualização (2026-12-16)

Em 16/12/2026, o robô diário do GitHub Actions falhou duas vezes:
execução #19 (agendada, início 06:03) e #20 (manual, 07:19). Nas
duas, a etapa de coleta morreu com timeout (30s, 3 tentativas) já
na primeira chamada à API do SAPL
(`parlamentares/mandato/?legislatura=43`); processamento,
validação e publicação nem rodaram. As execuções de 12 a 15/12
haviam concluído normalmente; o site ficou com os dados de
15/12 (07:22).

A coleta completa rodada localmente no mesmo dia (07:50–08:06)
concluiu íntegra: 570 requisições ao SAPL sem um único retry,
Diário Oficial ok, validação aprovada. Ou seja: API no ar e código
correto; o que falhou foi o caminho entre o runner do GitHub e o
SAPL (bloqueio por IP de datacenter estrangeiro, rota ou janela de
indisponibilidade — não dá para distinguir só pelo log). O que
faltava publicar era pequeno: nenhuma sessão, voto ou lei nova;
6 matérias a mais e tramitações.

Regime novo, aprovado em 16/12/2026:

- **Verificação diária silenciosa local.** Publicação só com
  mudança relevante: sessão nova, votação, lei publicada,
  audiência convocada, veto ou resposta do Executivo a
  requerimento. Tramitação miúda e matéria de rotina acumulam
  para a próxima publicação.
- **Robô do GitHub 1x/semana, sexta às 05:17** (Brasília), como
  reserva. Em push para `main`, coleta e processamento são
  pulados e publica-se os dados commitados após a validação —
  assim a coleta local publica mesmo se o SAPL estiver
  inacessível a partir do runner.
- **`coletar.py` mais paciente:** 5 tentativas com esperas de
  30s, 1min, 2min e 4min entre elas (janela ~8min), timeout de
  30s por tentativa mantido.

## Correção do coletor — respostas truncadas do SAPL (2026-12-19)

Na verificação de 19/12/2026, a coleta via `urllib` falhou duas
vezes com `IncompleteRead` no endpoint de parlamentares (5
tentativas cada), junto de `RemoteDisconnected` em outras
chamadas; `curl` e `requests` baixavam a mesma URL inteira. O
SAPL responde com `Content-Length` e `Connection: close`, sem
gzip nem chunked: sob instabilidade, o servidor/proxy fecha a
conexão antes de entregar todos os bytes anunciados, e o
`json.load` direto sobre o fluxo abortava a coleta inteira.

Correção, só com biblioteca padrão (o runner do GitHub não
garante `requests`):

- `scripts/coletar.py`: leitura do corpo em blocos de 64 KB;
  em `IncompleteRead`, aproveita o parcial e só aceita a
  resposta se o JSON parsear completo e tiver o formato da API
  (`results`); corpo truncado cai no retry existente (5
  tentativas, esperas de 30s/1/2/4min). Cabeçalhos explícitos
  `Accept-Encoding: identity` e `Connection: close`.
- `scripts/diario.py`: mesmo padrão de leitura em blocos; se o
  `Content-Length` anunciado for maior que o entregue, trata
  como erro e tenta de novo, para HTML truncado não perder
  dado em silêncio.

Teste em 19/12/2026: `py_compile` nos dois scripts; endpoint
que truncou buscado 5x sem erro; simulação de truncamento
(parcial íntegro aceito, parcial cortado rejeitado); coleta
completa local em ~16min, 570 requisições, **zero retries**,
Diário ok; processamento e validação aprovados com as mesmas
contagens do publicado no dia (89 sessões, 14.931 votos,
4.667 matérias, 249 leis). Dados de teste não republicados;
publicação só do código e desta nota.

## Troca do transporte do coletor (2026-12-21)

A correção de 19/12 (leitura em blocos + retry sobre urllib) foi
insuficiente: na verificação de 20/12/2026 o SAPL truncou as
respostas ao urllib de forma sistemática (IncompleteRead em
~48–52 KB, nas 5 tentativas), enquanto requests/curl baixaram a
mesma URL íntegra 3/3. Não era instabilidade aleatória: é
incompatibilidade sistemática entre o urllib e o servidor.

Correção aprovada por Dr. Filipe em 21/12/2026: transporte HTTP
trocado para curl via subprocess em `scripts/coletar.py` e
`scripts/diario.py` (curl existe aqui e no runner ubuntu do
GitHub Actions; sem dependência de requests). urllib fica só como
fallback se curl não existir. Mantidos User-Agent, timeout por
tentativa, retries espaçados, validação de JSON completo/formato
e contagem de requisições. curl com `--fail --silent
--show-error --compressed --max-time`; erro ou corpo truncado cai
no retry, nunca entra dado pela metade.

Teste em 21/12/2026: `py_compile` nos dois scripts; endpoints que
truncavam (sessões e parlamentares) buscados 3x cada, íntegros;
coleta completa em ~17min, 570 requisições ao SAPL, **zero
retries**, Diário ok; processamento e validação aprovados com as
mesmas contagens do publicado (89 sessões, 14.931 votos, 4.667
matérias, 249 leis, 10 audiências). Sem mudança relevante: dados
de teste não republicados, `site/` restaurado ao publicado.
Publicação só do código e desta nota.
