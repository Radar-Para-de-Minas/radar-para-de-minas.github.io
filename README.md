# Radar de Pará de Minas

Site cidadão, só com dados oficiais do SAPL da Câmara Municipal e do
Diário Oficial Eletrônico do Município de Pará de Minas-MG: presença,
propostas e votos nominais dos vereadores da legislatura atual; pauta,
decisões, atas e vídeos de cada sessão; agenda da Câmara, atividade
registrada por vereador, todas as matérias da Câmara com
tramitação/situação (incluindo projetos do Executivo e vetos), perfil
dos vereadores, bancadas e comissões, leis publicadas com vínculo
declarado ao projeto de origem e audiências públicas convocadas.
Sem nota; a única opinião fica confinada à seção de comentário
"O SAPL por dentro", sobre a atualização dos módulos do SAPL.

Site: https://radar-para-de-minas.github.io/

## Estrutura

- `site/` — site estático publicado no GitHub Pages (`index.html`,
  `style.css`, `app.js`, `data.json`, `sessoes.json`, `agenda.json`, `materias.json`,
  `materias-detalhe-2025.json`, `materias-detalhe-2026.json`,
  `sapl.json`, `diario.json`). Arquivos além do `data.json` são carregados sob demanda
  para não pesar a página inicial no celular.
- `scripts/coletar.py` — coleta educada e paginada da API pública
  do SAPL (vereadores, matérias, presença, votos, itens de pauta
  sessão a sessão, registros de votação, mesa diretora, comissões,
  participações e reuniões de comissões). Os dados brutos coletados
  não são versionados neste repositório.
- `scripts/processar.py` — classificação das propostas (regra escrita
  em `classificacao.md`), presença com justificativas, votos,
  busca por bairro/rua, pedidos repetidos → `site/data.json`;
  sessões → `site/sessoes.json`; agenda, bancadas e comissões →
  `site/agenda.json`; matérias/tramitação/documentos/pareceres →
  `site/materias.json` + detalhe por ano; contadores dos módulos
  vazios/parados → `site/sapl.json`.
- `scripts/diario.py` — coleta do Diário Oficial (leis, erratas de lei
  e convocações de audiência pública, 2025-2026 e incremental com
  marca d'água e cache da versão publicada). Falha do Diário é isolada:
  não derruba a atualização do SAPL. Só metadados e link oficial; sem
  texto integral e sem nome de quem publicou.
- `scripts/diario_vinculo.py` — cruzamento lei ↔ projeto aprovado por
  ementa, tipo, ano e cronologia, com nível declarado (confirmado,
  provável ou sem vínculo seguro), um-para-um.
- `scripts/atas.py` — extração de trechos fiéis das atas em PDF
  (Google Docs, Word e Ghostscript) só com a biblioteca padrão,
  recortados pelos títulos da própria ata. Sem resumo por IA:
  a ata resume as discussões e não é transcrição literal.
  Trechos já extraídos são reaproveitados (cache local e versão
  publicada); por execução, baixa no máximo 25 atas novas/alteradas
  (`RADAR_ATAS_LIMITE`), das mais recentes para as mais antigas.
  Falha num PDF não quebra o robô nem bloqueia a publicação.
- `scripts/validar.py` — trava que impede publicar uma coleta
  incompleta ou estranha (vereadores, propostas, votos, sessões,
  itens de pauta, registros de votação, comissões). Ata atrasada
  ou evento futuro ainda não cadastrado não bloqueiam.
- `scripts/gerar-previa.py` — prévia local completa em arquivo único,
  só para conferência. `scripts/gerar-previa-leve.py` — prévia leve
  (<600 KB, recorte com aviso) para abrir no celular.
- `classificacao.md` — regra de classificação das propostas.
- `conferencia.md` — conferência dos números.

## Limites declarados no site

- Pauta ≠ ata; item pautado ≠ item votado (“sem votação registrada”
  quando o SAPL não traz registro). Votação simbólica/em bloco pode
  não gerar voto individual.
- Presença na sessão ≠ presença na Ordem do Dia (duas listas oficiais).
- Agenda: só eventos já cadastrados no SAPL. A Agenda de Eventos do
  site oficial da Câmara não tem API/RSS/iCal e é apenas ligada, não
  coletada. Audiências públicas no SAPL estão paradas em 2018.
- Presença em reunião de comissão não é campo estruturado no SAPL
  (só consta na ata); a reunião cadastrada é mostrada sem afirmar
  presença do vereador.
- Situação da matéria é derivada (última tramitação, senão última
  votação, senão "sem tramitação registrada"); a tramitação desde
  2025 é esparsa e o status oficial de aguardando resposta do
  Executivo não é usado — a marcação é inferência declarada.
  Parecer-matéria ligado pela ementa é vínculo inferido e marcado.
  Lei resultante/sanção não fecha pelo SAPL (normas paradas).
- “O SAPL por dentro” é comentário do Radar, confinado à seção,
  com contadores diários e sem alvo pessoal.
- “Atividade registrada” não é a agenda completa do vereador nem
  medida de cumprimento: atendimentos no gabinete, visitas e
  reuniões externas podem não aparecer nas fontes oficiais.

## Atualização

Regime adotado em 16/12/2026: **verificação diária silenciosa**
feita localmente, e o site só muda quando houver **mudança
relevante** — sessão nova, votação, lei publicada, audiência
convocada, veto ou resposta do Executivo a requerimento.
Tramitação miúda e matéria de rotina acumulam e entram na próxima
publicação. Sem mudança relevante, nada é publicado e nenhum aviso
é gerado.

O workflow `.github/workflows/publicar.yml` é a reserva: roda às
**sextas-feiras às 05:17** (Brasília), também a cada envio para
`main` e manualmente:

1. Na execução agendada ou manual, o GitHub Actions roda
   `scripts/coletar.py` e `scripts/processar.py`. Em envio para
   `main` (push), coleta e processamento são pulados: publica-se os
   dados já commitados, coletados e conferidos localmente.
2. `scripts/validar.py` compara o resultado com a versão anterior.
   Se a coleta vier incompleta ou estranha (vereador faltando,
   queda de sessões ou queda maior que 2% em propostas/votos/itens/
   registros), o robô **não publica**: o site fica com a última
   versão boa.
3. Passando nas checagens, o Actions publica `site/` no GitHub Pages
   (inclui `sessoes.json` e `agenda.json`).

Motivo da mudança: em 16/12/2026 o SAPL ficou inacessível a partir
do runner do GitHub Actions — execuções #19 (agendada) e #20
(manual) falharam com timeout já na primeira chamada da coleta,
enquanto a coleta local do mesmo dia rodou íntegra. Detalhe em
`conferencia.md`.

Erros ou inconformidades podem ser apontados pelo formulário ligado
na seção “Achou um erro?” do site.
