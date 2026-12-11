# Radar de Pará de Minas

Site cidadão, só com dados oficiais do SAPL da Câmara Municipal de
Pará de Minas-MG: presença, propostas e votos nominais dos vereadores
da legislatura atual; pauta, decisões, atas e vídeos de cada sessão;
agenda da Câmara (próximas sessões e reuniões de comissões cadastradas
no SAPL) e atividade registrada por vereador. Sem nota, sem opinião.

Site: https://radar-para-de-minas.github.io/

## Estrutura

- `site/` — site estático publicado no GitHub Pages (`index.html`,
  `style.css`, `app.js`, `data.json`, `sessoes.json`, `agenda.json`).
  Sessões e agenda são arquivos separados, carregados sob demanda
  para não pesar a página inicial no celular.
- `scripts/coletar.py` — coleta educada e paginada da API pública
  do SAPL (vereadores, matérias, presença, votos, itens de pauta
  sessão a sessão, registros de votação, mesa diretora, comissões,
  participações e reuniões de comissões). Os dados brutos coletados
  não são versionados neste repositório.
- `scripts/processar.py` — classificação das propostas (regra escrita
  em `classificacao.md`), presença com justificativas, votos,
  busca por bairro/rua, pedidos repetidos → `site/data.json`;
  sessões (pauta/decisões/votos/presença/mesa/documentos/trechos da
  ata) → `site/sessoes.json`; agenda e comissões → `site/agenda.json`.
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
- `scripts/gerar-previa.py` — prévia local em arquivo único
  (`radar-para-de-minas-preview.html`), só para conferência.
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
- “Atividade registrada” não é a agenda completa do vereador nem
  medida de cumprimento: atendimentos no gabinete, visitas e
  reuniões externas podem não aparecer nas fontes oficiais.

## Atualização automática

O workflow `.github/workflows/publicar.yml` roda todo dia às 05:17
(Brasília), também a cada envio para `main` e manualmente:

1. O GitHub Actions roda `scripts/coletar.py` e
   `scripts/processar.py`.
2. `scripts/validar.py` compara o resultado com a versão anterior.
   Se a coleta vier incompleta ou estranha (vereador faltando,
   queda de sessões ou queda maior que 2% em propostas/votos/itens/
   registros), o robô **não publica**: o site fica com a última
   versão boa.
3. Passando nas checagens, o Actions publica `site/` no GitHub Pages
   (inclui `sessoes.json` e `agenda.json`).

Erros ou inconformidades podem ser apontados pelo formulário ligado
na seção “Achou um erro?” do site.
