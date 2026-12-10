# Radar de Pará de Minas

Site cidadão, só com dados oficiais do SAPL da Câmara Municipal de
Pará de Minas-MG: presença, propostas e votos nominais dos vereadores
da legislatura atual. Sem nota, sem opinião.

Site: https://radar-para-de-minas.github.io/

## Estrutura

- `site/` — site estático publicado no GitHub Pages
  (`index.html`, `style.css`, `app.js`, `data.json`).
- `scripts/coletar.py` — coleta educada e paginada da API pública
  do SAPL. Os dados brutos coletados não são versionados neste
  repositório.
- `scripts/processar.py` — classificação das propostas (regra escrita
  em `classificacao.md`), presença com justificativas, votos,
  busca por bairro/rua e pedidos repetidos → `site/data.json`.
- `scripts/validar.py` — trava que impede publicar uma coleta
  incompleta ou estranha.
- `classificacao.md` — regra de classificação das propostas.
- `conferencia.md` — conferência dos números da primeira versão.

## Atualização automática

O workflow `.github/workflows/publicar.yml` roda todo dia às 05:17
(Brasília), também a cada envio para `main` e manualmente:

1. O GitHub Actions roda `scripts/coletar.py` e
   `scripts/processar.py`.
2. `scripts/validar.py` compara o resultado com a versão anterior.
   Se a coleta vier incompleta ou estranha (vereador faltando,
   queda de sessões ou queda maior que 2% em propostas/votos),
   o robô **não publica**: o site fica com a última versão boa.
3. Passando nas checagens, o Actions publica `site/` no GitHub Pages.

Erros ou inconformidades podem ser apontados pelo formulário ligado
na seção “Achou um erro?” do site.
