"use strict";
const GRUPOS = {
  melhoria: "Pedidos de melhoria nos bairros",
  cobranca: "Perguntas e cobranças",
  homenagem: "Homenagens",
  lei: "Propostas de lei",
  outros: "Outros"
};
let D = null;
let S = null; // sessoes.json, carregado sob demanda
let sessoesCarregando = null;
let A = null; // agenda.json, carregado sob demanda
let agendaCarregando = null;
let M = null; // materias.json, carregado sob demanda
let materiasCarregando = null;
const detalheCache = {};
let SP = null; // sapl.json, carregado sob demanda
let saplCarregando = null;
let DI = null; // diario.json, carregado sob demanda
let diarioCarregando = null;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const norm = s => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const fmtData = d => d ? d.split("-").reverse().join("/") : "";

function propHTML(p) {
  const autores = p.autores_nomes.join(", ");
  return `<div class="prop">
    <div class="titulo">${esc(p.titulo)}</div>
    <div class="data">${fmtData(p.data)} · ${esc(GRUPOS[p.grupo])} · autor(es): ${esc(autores)}</div>
    <p>${esc(p.ementa)}</p>
    <a class="fonte" href="#materia-${p.id}">andamento e documentos no Radar</a> ·
    <a class="fonte" href="${esc(p.url)}" target="_blank" rel="noopener">fonte oficial (SAPL)</a>
  </div>`;
}

function renderLista() {
  $("#lista-vereadores").innerHTML = D.vereadores.map(v => `
    <button class="card" data-id="${v.id}">
      <div class="nome">${esc(v.nome)}</div>
      <div class="partido">${esc(v.partido)}</div>
      <div class="nums">
        <span><b>${v.presenca.presentes}/${v.presenca.total}</b>presenças</span>
        <span><b>${v.total_propostas}</b>propostas</span>
        <span><b>${v.votos.total}</b>votos registrados</span>
      </div>
    </button>`).join("");
  document.querySelectorAll(".card").forEach(c =>
    c.addEventListener("click", () => renderFicha(+c.dataset.id)));
}

function renderFicha(id) {
  const v = D.vereadores.find(x => x.id === id);
  const props = D.propostas.filter(p => p.autores.includes(id));
  const porGrupo = Object.keys(GRUPOS).map(g => {
    const lst = props.filter(p => p.grupo === g);
    if (!lst.length) return "";
    return `<details><summary>${esc(GRUPOS[g])} — ${lst.length}</summary>${lst.map(propHTML).join("")}</details>`;
  }).join("");
  const votos = v.votos_recentes.map(x =>
    `<tr><td>${fmtData(x.data)}</td><td>${esc(x.voto)}</td><td>${esc(x.materia)}</td></tr>`).join("");
  $("#ficha-conteudo").innerHTML = `
    <h2>${esc(v.nome)} <span class="partido">(${esc(v.partido)})</span></h2>
    <p><a class="fonte" href="${esc(v.url)}" target="_blank" rel="noopener">ficha oficial no SAPL</a></p>
    ${perfilHTML(v)}
    <h3>Presença nas sessões</h3>
    <p>Presente em <strong>${v.presenca.presentes} de ${v.presenca.total} sessões</strong>
    (${fmtData(D.meta.sessoes_inicio)} a ${fmtData(D.meta.sessoes_fim)}).
    Ausências com justificativa registrada: ${v.presenca.justificadas}.
    Ausências sem justificativa localizada nos dados: ${v.presenca.sem_justificativa}.
    <a class="fonte" href="${esc(D.meta.url_sessoes)}" target="_blank" rel="noopener">fonte oficial (sessões no SAPL)</a></p>
    <p class="meta">Régua: presença na lista oficial da sessão. Presença só na Ordem do Dia: ${v.presenca.ordem_dia} de ${v.presenca.total}.
    Sessão sem lista de presença não conta como falta de ninguém.</p>
    <h3>Propostas apresentadas (${props.length})</h3>
    <p class="meta">Conta cada proposta em que o vereador aparece como autor, sozinho ou com outros.
    Toque num grupo para abrir proposta por proposta.</p>
    ${porGrupo}
    <h3>Votos</h3>
    <p>Votos nominais registrados: <strong>${v.votos.total}</strong>
    (Sim ${v.votos.sim} · Não ${v.votos.nao} · Não votou ${v.votos.nao_votou}).
    Votação simbólica ou em bloco pode não gerar voto individual, então este número não é “todas as votações”.</p>
    <details><summary>Últimos votos registrados</summary>
    <table><tr><th>Data</th><th>Voto</th><th>Matéria</th></tr>${votos}</table></details>
    <div id="atividade"><p class="meta">Carregando a atividade registrada…</p></div>`;
  Promise.all([carregarSessoes(), carregarAgenda()]).then(() => renderAtividade(v));
  $("#ficha").hidden = false;
  $("#ficha").scrollIntoView({behavior: "smooth"});
}

function perfilHTML(v) {
  const pf = v.perfil || {};
  const itens = [
    ["Gabinete", pf.gabinete], ["Profissão", pf.profissao],
    ["Escolaridade", pf.escolaridade], ["Locais de atuação", pf.locais_atuacao],
    ["Votos recebidos na eleição", pf.votos_recebidos != null
      ? pf.votos_recebidos.toLocaleString("pt-BR") : null],
  ].filter(([, x]) => x != null && x !== "");
  const fil = (pf.filiacoes || []).map(f =>
    `${esc(f.partido)}${f.desde ? ` desde ${fmtData(f.desde)}` : ""}${f.ate ? ` até ${fmtData(f.ate)}` : ""}`).join("; ");
  if (!itens.length && !pf.foto && !pf.biografia && !fil) return "";
  return `<h3>Perfil ${badge("badge-oficial", "cadastro oficial do SAPL")}</h3>
    <div class="perfil">
      ${pf.foto ? `<img src="${esc(pf.foto)}" alt="Foto oficial de ${esc(v.nome)}" loading="lazy" width="120" height="140">` : ""}
      <dl>${itens.map(([k, x]) => `<dt>${esc(k)}</dt><dd>${esc(x)}</dd>`).join("")}
      ${fil ? `<dt>Filiações partidárias registradas</dt><dd>${fil}</dd>` : ""}</dl>
    </div>
    ${pf.biografia ? `<details><summary>Biografia cadastrada no SAPL</summary><p>${esc(pf.biografia)}</p></details>` : ""}
    <p class="meta">Dados do cadastro oficial; podem estar desatualizados na fonte.
    Nenhum telefone ou e-mail pessoal é publicado aqui.</p>`;
}

function buscar() {
  const q = norm($("#q").value.trim());
  const box = $("#resultado-busca");
  if (q.length < 3) { box.innerHTML = "<p>Digite pelo menos 3 letras.</p>"; return; }
  const hits = D.propostas.filter(p => norm(p.ementa).includes(q));
  box.innerHTML = `<p><strong>${hits.length}</strong> proposta(s) citam “${esc($("#q").value.trim())}” no texto oficial.</p>`
    + hits.slice(0, 200).map(propHTML).join("")
    + (hits.length > 200 ? "<p>Mostrando as 200 primeiras.</p>" : "");
}

function renderRepetidos() {
  $("#lista-repetidos").innerHTML = D.repetidos.map(r => `
    <div class="rep"><strong>${esc(r.local)}</strong> — ${esc(r.servico)}:
    ${r.count} pedidos (${r.datas.map(fmtData).join(", ")})
    <details><summary>Ver os pedidos</summary>
    ${r.proposta_ids.map(id => propHTML(D.propostas.find(p => p.id === id))).join("")}
    </details></div>`).join("") || "<p>Nenhum pedido repetido encontrado com a régua atual.</p>";
}

const badge = (classe, texto) => `<span class="badge ${classe}">${esc(texto)}</span>`;

function resultadoBadge(it) {
  if (!it.resultado) return badge("badge-sem", "sem votação registrada");
  const r = norm(it.resultado);
  if (r.startsWith("aprovad")) return badge("badge-aprovado", it.resultado);
  if (r.startsWith("rejeitad")) return badge("badge-rejeitado", it.resultado);
  return badge("badge-outro", it.resultado);
}

function carregarSessoes() {
  if (S) return Promise.resolve(S);
  if (!sessoesCarregando) {
    const fonte = window.__RADAR_SESSOES__
      ? Promise.resolve(window.__RADAR_SESSOES__)
      : fetch("sessoes.json").then(r => r.json());
    sessoesCarregando = fonte.then(d => { S = d; renderSessoes(); return d; })
      .catch(() => { $("#sessoes-meta").textContent = "Não foi possível carregar as sessões."; });
  }
  return sessoesCarregando;
}

function renderSessoes() {
  const m = S.meta;
  $("#sessoes-meta").textContent =
    `${m.total_sessoes} sessões · ${m.total_itens} itens de pauta · ${m.total_registros} registros de votação · ` +
    `${m.atas_publicadas} atas publicadas (${m.atas_extraidas} com trechos aqui) · ${m.videos} vídeos.`;
  $("#lista-sessoes").innerHTML = S.sessoes.map(s => `
    <button class="sessao-card" data-sessao="${s.id}">
      <div class="titulo">${esc(s.titulo)}</div>
      <div class="linha">${fmtData(s.data)}${s.hora_inicio ? ` · ${esc(s.hora_inicio)}${s.hora_fim ? "–" + esc(s.hora_fim) : ""}` : ""}
      · ${s.resumo.presentes} presentes · ${s.resumo.itens} itens na pauta</div>
      <div class="linha">${badge("badge-conta", "conta do Radar")}
      ${s.resumo.aprovados} aprovados · ${s.resumo.rejeitados} rejeitados${
        s.resumo.outro_resultado ? ` · ${s.resumo.outro_resultado} outro resultado` : ""}${
        s.resumo.sem_registro ? ` · ${s.resumo.sem_registro} sem votação registrada` : ""}
      ${s.ata_url ? badge("badge-oficial", "ata") : badge("badge-sem", "ata ainda não publicada")}
      ${s.video ? badge("badge-oficial", "vídeo") : ""}</div>
    </button>`).join("");
  document.querySelectorAll("[data-sessao]").forEach(c =>
    c.addEventListener("click", () => { location.hash = `sessao-${c.dataset.sessao}`; }));
}

function itemHTML(it) {
  const placar = it.placar
    ? `<span class="placar">Placar oficial: ${it.placar.sim} Sim × ${it.placar.nao} Não${
        it.placar.abstencoes ? ` · ${it.placar.abstencoes} abstenção(ões)` : ""}</span>`
    : "Sem placar registrado no SAPL para este item.";
  const ordemVotos = ["Sim", "Não", "Abstenção", "Não Votou"];
  const grupos = ordemVotos.concat(Object.keys(it.votos).filter(k => !ordemVotos.includes(k)))
    .filter(k => (it.votos[k] || []).length)
    .map(k => `<p class="votos-grupo"><strong>${esc(k)} (${it.votos[k].length}):</strong> ${esc(it.votos[k].join(", "))}</p>`)
    .join("");
  return `<div class="item">
    <div class="titulo">${it.numero_ordem}. ${esc(it.titulo)} ${resultadoBadge(it)}</div>
    <div class="data">${it.fonte === "expediente" ? "Expediente" : "Ordem do Dia"} · votação ${esc(it.tipo_votacao)}${
      it.observacao ? ` · ${esc(it.observacao)}` : ""}${
      it.autores.length ? ` · autor(es): ${esc(it.autores.join(", "))}` : ""}</div>
    ${it.ementa ? `<p>${esc(it.ementa)}</p>` : ""}
    <p>${placar}${it.registros > 1 ? ` <span class="meta">(${it.registros} registros de votação; placar do último)</span>` : ""}</p>
    ${it.registro_observacao ? `<p class="meta">Observação do registro oficial: ${esc(it.registro_observacao)}</p>` : ""}
    ${grupos ? `<details><summary>Votos nominais registrados</summary>${grupos}
      <p class="meta">Votação simbólica ou em bloco pode não gerar voto individual.</p></details>` : ""}
    <p>${it.url_materia ? `<a class="fonte" href="${esc(it.url_materia)}" target="_blank" rel="noopener">matéria no SAPL</a> · ` : ""}
    <a class="fonte" href="${esc(it.url_item)}" target="_blank" rel="noopener">item da pauta no SAPL</a></p>
  </div>`;
}

function ataHTML(s) {
  if (!s.ata_url) {
    return `<p>${badge("badge-sem", "ata ainda não publicada no SAPL")}
      Quando a Câmara publicar, os trechos de discussão aparecem aqui na próxima atualização do site.
      Enquanto isso, confira o vídeo e o resumo oficial da sessão.</p>`;
  }
  if (s.ata.status !== "extraida" || !s.ata.secoes.length) {
    return `<p>${badge("badge-trecho", "trechos ainda não extraídos")}
      A ata oficial está publicada, mas os trechos ainda não foram extraídos para esta página.
      <a class="fonte" href="${esc(s.ata_url)}" target="_blank" rel="noopener">Ler a ata oficial completa (PDF)</a></p>`;
  }
  const secoes = s.ata.secoes.map((sec, i) => {
    const titulo = sec.titulo || "Abertura e presença (trecho inicial da ata)";
    const aberta = /discuss|tribuna|oradores/i.test(titulo) || i === 0;
    return `<details ${aberta ? "open" : ""}><summary>${esc(titulo)}</summary>
      <p class="trecho">${esc(sec.texto)}</p></details>`;
  }).join("");
  return `<p>${badge("badge-trecho", "trechos fiéis da ata oficial")}
    A ata resume as discussões e falas — não é transcrição literal da reunião.
    Os trechos abaixo são recortados pelos títulos da própria ata, sem reescrita${
      s.ata.truncado ? ", e os mais longos foram cortados com “[…]”" : ""}.
    <a class="fonte" href="${esc(s.ata_url)}" target="_blank" rel="noopener">Ata oficial completa (PDF)</a></p>${secoes}`;
}

function renderSessao(id) {
  carregarSessoes().then(() => {
    if (!S) return;
    const s = S.sessoes.find(x => x.id === id);
    if (!s) return;
    const p = s.presenca;
    const docs = [
      `<a href="${esc(s.pauta_pdf)}" target="_blank" rel="noopener">Pauta da sessão (PDF oficial)</a>`,
      `<a href="${esc(s.resumo_pdf)}" target="_blank" rel="noopener">Resumo oficial da sessão (PDF)</a>`,
      s.ata_url
        ? `<a href="${esc(s.ata_url)}" target="_blank" rel="noopener">Ata oficial (PDF)</a>`
        : `<span class="indisponivel">Ata ainda não publicada no SAPL</span>`,
      s.video
        ? `<a href="${esc(s.video)}" target="_blank" rel="noopener">Vídeo da sessão</a>`
        : `<span class="indisponivel">Sem vídeo no SAPL</span>`,
      `<a href="${esc(s.url)}" target="_blank" rel="noopener">Página oficial da sessão no SAPL</a>`,
    ].join("");
    $("#sessao-conteudo").innerHTML = `
      <h2>${esc(s.titulo)}</h2>
      <p class="meta">${fmtData(s.data)}${s.hora_inicio ? ` · ${esc(s.hora_inicio)}${s.hora_fim ? " às " + esc(s.hora_fim) : ""}` : ""}</p>
      <div class="resumo-box">
        <p>${badge("badge-conta", "resumo rápido — conta do Radar sobre dado oficial")}</p>
        <p><strong>${s.resumo.itens} itens na pauta</strong> · ${s.resumo.aprovados} aprovados ·
        ${s.resumo.rejeitados} rejeitados${s.resumo.outro_resultado ? ` · ${s.resumo.outro_resultado} outro resultado` : ""}${
          s.resumo.sem_registro ? ` · ${s.resumo.sem_registro} sem votação registrada` : ""} ·
        ${s.resumo.registros} registros de votação · ${s.resumo.votos_nominais} votos nominais.<br>
        Presentes: <strong>${s.resumo.presentes} de 17</strong> na lista da sessão ·
        ${s.resumo.presentes_ordem_dia} de 17 na lista da Ordem do Dia.</p>
      </div>
      <h3>Documentos e gravação ${badge("badge-oficial", "dado oficial do SAPL")}</h3>
      <div class="docs">${docs}</div>
      <h3>Pauta e decisões, na ordem ${badge("badge-oficial", "dado oficial do SAPL")}</h3>
      <p class="meta">Item pautado não é item votado. “Sem votação registrada” significa que o SAPL
      não traz registro de votação para o item — pode ter sido retirado, adiado ou votado sem registro individual.</p>
      ${s.itens.length ? s.itens.map(itemHTML).join("") : "<p>Nenhum item de pauta registrado no SAPL para esta sessão.</p>"}
      ${s.expediente_textos.length ? `<h3>Expediente</h3>${s.expediente_textos.map(e =>
        `<details><summary>${esc(e.titulo)}</summary><p class="trecho">${esc(e.texto)}</p></details>`).join("")}` : ""}
      <h3>Discussões e falas registradas na ata oficial</h3>
      ${ataHTML(s)}
      <h3>Presença ${badge("badge-oficial", "listas oficiais do SAPL")}</h3>
      <p><strong>Presentes na sessão (${p.presentes.length}):</strong> ${esc(p.presentes.join(", ") || "nenhum registrado")}</p>
      <p><strong>Ausentes com justificativa registrada (${p.ausentes_justificados.length}):</strong>
        ${p.ausentes_justificados.length
          ? esc(p.ausentes_justificados.map(a => a.nome + (a.observacao ? ` (${a.observacao})` : "")).join(", "))
          : "nenhum"}</p>
      <p><strong>Ausentes sem justificativa localizada nos dados (${p.ausentes_sem_justificativa.length}):</strong>
        ${esc(p.ausentes_sem_justificativa.join(", ") || "nenhum")}
        <span class="meta">Isso não prova falta injustificada; só diz que nenhuma justificativa foi encontrada nos dados consultados.</span></p>
      <p><strong>Presença na Ordem do Dia (${p.ordem_dia_presentes.length}):</strong> ${esc(p.ordem_dia_presentes.join(", ") || "nenhum registrado")}</p>
      ${p.ordem_dia_ausentes.length ? `<p><strong>Fora da lista da Ordem do Dia:</strong> ${esc(p.ordem_dia_ausentes.join(", "))}</p>` : ""}
      ${s.mesa.length ? `<h3>Mesa diretora da sessão</h3><ul>${s.mesa.map(m =>
        `<li><strong>${esc(m.cargo)}:</strong> ${esc(m.nome)}</li>`).join("")}</ul>` : ""}
      <p><a class="fonte" href="${esc(s.url)}" target="_blank" rel="noopener">fonte oficial (sessão no SAPL)</a></p>`;
    $("#sessao").hidden = false;
    $("#sessao").scrollIntoView({behavior: "smooth"});
  });
}

function carregarAgenda() {
  if (A) return Promise.resolve(A);
  if (!agendaCarregando) {
    const fonte = window.__RADAR_AGENDA__
      ? Promise.resolve(window.__RADAR_AGENDA__)
      : fetch("agenda.json").then(r => r.json());
    agendaCarregando = fonte.then(d => { A = d; renderAgenda(); return d; })
      .catch(() => { $("#agenda-meta").textContent = "Não foi possível carregar a agenda."; });
  }
  return agendaCarregando;
}

function reuniaoHTML(r) {
  return `<div class="rep"><strong>${esc(r.comissao)}</strong> — reunião ${r.numero ?? ""}<br>
    ${fmtData(r.data)}${r.hora_inicio ? ` às ${esc(r.hora_inicio)}` : ""}${r.local ? ` · ${esc(r.local)}` : ""}
    ${r.tema ? `<br>${esc(r.tema)}` : ""}
    <br>${r.pauta_url ? `<a class="fonte" href="${esc(r.pauta_url)}" target="_blank" rel="noopener">pauta (PDF oficial)</a> · ` : ""}
    ${r.ata_url ? `<a class="fonte" href="${esc(r.ata_url)}" target="_blank" rel="noopener">ata (PDF oficial)</a> · ` : ""}
    <a class="fonte" href="${esc(r.url)}" target="_blank" rel="noopener">reunião no SAPL</a></div>`;
}

function renderAgenda() {
  const m = A.meta;
  $("#agenda-meta").textContent =
    `Fontes conferidas em ${fmtData(m.conferido_em)} · ${m.total_comissoes} comissões · ` +
    `${m.total_reunioes_comissoes} reuniões de comissões desde 2025 ` +
    `(${m.reunioes_com_pauta} com pauta, ${m.reunioes_com_ata} com ata).`;
  const prox = A.proximas_sessoes.length
    ? A.proximas_sessoes.map(s => `<div class="rep"><strong>${esc(s.titulo)}</strong><br>
        ${fmtData(s.data)}${s.hora_inicio ? ` às ${esc(s.hora_inicio)}` : ""}<br>
        <a class="fonte" href="#sessao-${s.id}">ver no Radar</a> ·
        <a class="fonte" href="${esc(s.pauta_pdf)}" target="_blank" rel="noopener">pauta (PDF oficial)</a> ·
        <a class="fonte" href="${esc(s.url)}" target="_blank" rel="noopener">sessão no SAPL</a></div>`).join("")
    : `<p>${badge("badge-sem", "nenhuma sessão futura cadastrada no SAPL")}
       na conferência de ${fmtData(m.conferido_em)}. A próxima sessão pode ser cadastrada depois;
       confira também a Agenda de Eventos do site oficial.</p>`;
  const reunFut = A.reunioes_futuras.length
    ? A.reunioes_futuras.map(reuniaoHTML).join("")
    : `<p>${badge("badge-sem", "nenhuma reunião de comissão futura cadastrada no SAPL")}
       na conferência de ${fmtData(m.conferido_em)}.</p>`;
  const comissoes = A.comissoes.map(c => `
    <details><summary>${esc(c.titulo)} — ${c.reunioes_total} reuniões desde 2025${
      c.ultima_reuniao ? `, última em ${fmtData(c.ultima_reuniao)}` : ""}</summary>
      ${c.finalidade ? `<details><summary>Finalidade cadastrada</summary><p class="trecho">${esc(c.finalidade)}</p></details>` : ""}
      <p class="meta">Local de reunião: ${esc(c.local_reuniao || "não informado no SAPL")} ·
      Periodicidade: ${esc(c.periodicidade || "não informada no SAPL")}</p>
      ${c.membros.length ? `<p><strong>Membros atuais (SAPL):</strong> ${esc(c.membros.map(
        x => `${x.nome} (${x.cargo}${x.titular ? "" : ", suplente"})`).join("; "))}</p>` : ""}
      <p class="meta">Presença em reunião de comissão não é campo estruturado no SAPL; consta só na ata de cada reunião.</p>
      <p><a class="fonte" href="${esc(c.url)}" target="_blank" rel="noopener">comissão no SAPL</a></p>
    </details>`).join("");
  const hojeISO = new Date().toISOString().slice(0, 10);
  const aud = A.audiencias || [];
  const audFut = aud.filter(a => (a.data_evento || "") >= hojeISO);
  const audPass = aud.filter(a => (a.data_evento || "") < hojeISO).reverse();
  const audHTML = a => `<div class="rep"><strong>Audiência pública</strong>
    ${a.edital ? `nº ${a.edital.numero}/${a.edital.ano} ` : ""}— ${esc(a.orgao || "")}<br>
    ${a.data_evento ? fmtData(a.data_evento) : "data não localizada no edital"}${a.hora ? ` às ${esc(a.hora)}` : ""}
    ${a.hora_original ? `<span class="meta">(horário corrigido por errata; antes ${esc(a.hora_original)})</span>` : ""}
    ${a.local ? ` · ${esc(a.local)}` : ""}
    <br>${esc(a.tema || "")}
    <br>${a.materia_id ? `<a class="fonte" href="#materia-${a.materia_id}">projeto citado, no Radar</a> · ` : ""}
    <a class="fonte" href="${esc(a.url)}" target="_blank" rel="noopener">convocação no Diário Oficial</a>
    ${a.errata_url ? ` · <a class="fonte" href="${esc(a.errata_url)}" target="_blank" rel="noopener">errata</a>` : ""}</div>`;
  $("#agenda-conteudo").innerHTML = `
    <h3>Audiências públicas futuras ${badge("badge-oficial", "convocadas no Diário Oficial")}</h3>
    ${audFut.length ? audFut.map(audHTML).join("")
      : `<p>${badge("badge-sem", "nenhuma audiência futura localizada no Diário Oficial")}
         na conferência de ${fmtData(m.conferido_em)}.</p>`}
    <h3>Próximas sessões plenárias ${badge("badge-oficial", "cadastradas no SAPL")}</h3>${prox}
    <h3>Reuniões de comissões futuras ${badge("badge-oficial", "cadastradas no SAPL")}</h3>${reunFut}
    <h3>Reuniões de comissões recentes</h3>
    ${A.reunioes_recentes.slice(0, 10).map(reuniaoHTML).join("")}
    ${A.reunioes_recentes.length > 10 ? `<details><summary>Ver mais reuniões recentes</summary>
      ${A.reunioes_recentes.slice(10).map(reuniaoHTML).join("")}</details>` : ""}
    <h3>Bancadas e bloco ${badge("badge-oficial", "cadastro do SAPL")}</h3>
    ${(A.bancadas || []).map(b => `<div class="rep"><strong>Bancada ${esc(b.nome)}</strong>
      ${b.descricao ? `<br>${esc(b.descricao)}` : ""}
      <br><span class="meta">Liderança consta só como texto na descrição do cadastro, sem atualização estruturada.</span></div>`).join("")
      || "<p>Nenhuma bancada cadastrada para a legislatura atual.</p>"}
    ${(A.blocos || []).map(b => `<div class="rep"><strong>Bloco ${esc(b.nome)}</strong>
      ${b.descricao ? `<br>${esc(b.descricao)}` : ""}
      <br><span class="meta">Membros e liderança do bloco atual não têm cadastro estruturado; só o texto acima.</span></div>`).join("")}
    <h3>Comissões e membros</h3>${comissoes}
    <h3>Sessões mais recentes realizadas</h3>
    ${A.sessoes_recentes.map(s => `<div class="rep"><a href="#sessao-${s.id}">${esc(s.titulo)}</a>
      · ${fmtData(s.data)}</div>`).join("")}
    ${audPass.length ? `<h3>Audiências públicas realizadas (convocações no Diário)</h3>
      ${audPass.slice(0, 5).map(audHTML).join("")}
      ${audPass.length > 5 ? `<details><summary>Ver audiências anteriores</summary>
        ${audPass.slice(5).map(audHTML).join("")}</details>` : ""}` : ""}
    <p><a class="fonte" href="${esc(m.site_oficial)}" target="_blank" rel="noopener">
      Site oficial da Câmara — Agenda de Eventos (solenidades e eventos institucionais)</a></p>`;
}

/* Atividade registrada: linha do tempo montada no navegador a partir
   de data.json + sessoes.json + agenda.json. Não é agenda individual. */
function eventosAtividade(v) {
  const ev = [];
  D.propostas.filter(p => p.autores.includes(v.id)).forEach(p => {
    if (p.data) ev.push({data: p.data, tipo: "proposta",
      texto: `<strong>Proposta protocolada:</strong> ${esc(p.titulo)} (${esc(GRUPOS[p.grupo])})`,
      link: p.url, linkTexto: "matéria no SAPL"});
  });
  if (S) {
    const nomes = [norm(v.nome_completo || ""), norm(v.nome)].filter(n => n.length > 5);
    S.sessoes.forEach(s => {
      const presente = s.presenca.presentes.includes(v.nome);
      const just = s.presenca.ausentes_justificados.some(a => a.nome === v.nome);
      ev.push({data: s.data, tipo: "sessao",
        texto: presente
          ? `<strong>Presente</strong> na ${esc(s.titulo)}`
          : `<strong>Ausente</strong> na ${esc(s.titulo)}${just ? " (justificativa registrada)" : " (sem justificativa localizada nos dados)"}`,
        link: `#sessao-${s.id}`, linkTexto: "ver a sessão"});
      const cont = {};
      s.itens.forEach(it => Object.entries(it.votos).forEach(([voto, lista]) => {
        if (lista.includes(v.nome)) cont[voto] = (cont[voto] || 0) + 1;
      }));
      const totalVotos = Object.values(cont).reduce((a, b) => a + b, 0);
      if (totalVotos) ev.push({data: s.data, tipo: "voto",
        texto: `<strong>${totalVotos} votos nominais</strong> na ${esc(s.titulo)} ` +
          `(${Object.entries(cont).map(([k, n]) => `${n} ${esc(k)}`).join(" · ")})`,
        link: `#sessao-${s.id}`, linkTexto: "ver votos item a item"});
      if (s.ata.status === "extraida") {
        s.ata.secoes.forEach(sec => {
          if (!/discuss|tribuna|oradores/i.test(sec.titulo || "")) return;
          const textoNorm = norm(sec.texto);
          const nome = nomes.find(n => textoNorm.includes(n));
          if (!nome) return;
          const i = textoNorm.indexOf(nome);
          const trecho = sec.texto.slice(Math.max(0, i - 80), i + nome.length + 220).trim();
          ev.push({data: s.data, tipo: "fala",
            texto: `<strong>Fala/discussão registrada na ata</strong> (${esc(sec.titulo)}, ${esc(s.titulo)}): “${esc(trecho)}…”`,
            link: s.ata_url, linkTexto: "ata oficial completa"});
        });
      }
    });
  }
  if (A) {
    A.participacoes.filter(p => p.parlamentar_id === v.id).forEach(p => {
      if (p.desde) ev.push({data: p.desde, tipo: "comissao",
        texto: `<strong>Participação em comissão:</strong> ${esc(p.cargo)}${p.titular ? "" : " (suplente)"} na ${esc(p.comissao)}${p.ate ? `, até ${fmtData(p.ate)}` : ""}`,
        link: `${"https://sapl.parademinas.mg.leg.br"}/comissao/${p.comissao_id}`, linkTexto: "comissão no SAPL"});
      A.reunioes.filter(r => r.comissao_id === p.comissao_id && r.data &&
          (!p.desde || r.data >= p.desde) && (!p.ate || r.data <= p.ate))
        .forEach(r => ev.push({data: r.data, tipo: "comissao",
          texto: `<strong>Reunião cadastrada da comissão de que faz parte:</strong> ${esc(r.comissao)}` +
            `${r.tema ? ` — ${esc(r.tema)}` : ""} <span class="meta">(presença não afirmada: não é campo estruturado no SAPL)</span>`,
          link: r.url, linkTexto: "reunião no SAPL"}));
    });
  }
  return ev.sort((a, b) => b.data.localeCompare(a.data));
}

const TIPOS_ATIVIDADE = {sessao: "Sessões (presença)", voto: "Votos", proposta: "Propostas",
                         comissao: "Comissões", fala: "Falas em ata"};

function renderAtividade(v) {
  const box = $("#atividade");
  if (!box) return;
  const todos = eventosAtividade(v);
  let limite = 30;
  box.innerHTML = `
    <h3>Atividade registrada</h3>
    <p class="resumo-box"><strong>Isto não é a agenda completa do vereador.</strong>
    É apenas a atividade registrada nas fontes oficiais consultadas.
    Atendimentos no gabinete, visitas e reuniões externas podem não aparecer.</p>
    <div class="busca-box" style="flex-wrap:wrap">
      <select id="at-tipo"><option value="">Todos os tipos</option>${
        Object.entries(TIPOS_ATIVIDADE).map(([k, t]) =>
          `<option value="${k}">${esc(t)}</option>`).join("")}</select>
      <input id="at-de" type="date" aria-label="De">
      <input id="at-ate" type="date" aria-label="Até">
    </div>
    <div id="at-lista"></div>
    <button id="at-mais" type="button">Mostrar mais</button>`;
  const desenhar = () => {
    const tipo = $("#at-tipo").value, de = $("#at-de").value, ate = $("#at-ate").value;
    const filtrados = todos.filter(e => (!tipo || e.tipo === tipo) &&
      (!de || e.data >= de) && (!ate || e.data <= ate));
    $("#at-lista").innerHTML =
      `<p class="meta">${filtrados.length} registro(s) nas fontes oficiais consultadas.</p>` +
      filtrados.slice(0, limite).map(e => `<div class="rep">
        <span class="meta">${fmtData(e.data)} · ${esc(TIPOS_ATIVIDADE[e.tipo] || e.tipo)}</span><br>
        ${e.texto}<br><a class="fonte" href="${esc(e.link)}" ${
          e.link.startsWith("#") ? "" : 'target="_blank" rel="noopener"'}>${esc(e.linkTexto)}</a></div>`).join("");
    $("#at-mais").hidden = filtrados.length <= limite;
  };
  ["at-tipo", "at-de", "at-ate"].forEach(id =>
    $("#" + id).addEventListener("change", () => { limite = 30; desenhar(); }));
  $("#at-mais").addEventListener("click", () => { limite += 30; desenhar(); });
  desenhar();
}


/* Matérias da Câmara: índice leve + detalhe por ano sob demanda. */
const CATEGORIAS = {executivo: "Executivo Municipal", vereador: "Vereador(a)",
  comissao: "Comissão", procuradoria: "Procuradoria", mesa: "Mesa Diretora",
  orgao: "Órgão", bancada: "Bancada", bloco: "Bloco", camara_junior: "Câmara Júnior",
  outros: "Outros"};

function carregarMaterias() {
  if (M) return Promise.resolve(M);
  if (!materiasCarregando) {
    const fonte = window.__RADAR_MATERIAS__
      ? Promise.resolve(window.__RADAR_MATERIAS__)
      : fetch("materias.json").then(r => r.json());
    materiasCarregando = fonte.then(d => { M = d; renderMaterias(); return d; })
      .catch(() => { $("#materias-meta").textContent = "Não foi possível carregar as matérias.";
                     materiasCarregando = null; });
  }
  return materiasCarregando;
}

function situacaoHTML(m) {
  const fonte = m.situacao_fonte === "tramitacao" ? badge("badge-oficial", "tramitação oficial")
    : m.situacao_fonte === "votacao" ? badge("badge-conta", "pela última votação")
    : badge("badge-sem", "sem registro");
  return `${fonte} <strong>${esc(m.situacao)}</strong>${
    m.situacao_desde ? ` <span class="meta">desde ${fmtData(m.situacao_desde)}${
      m.dias_parado != null ? ` (${m.dias_parado} dias sem novo registro localizado)` : ""}</span>` : ""}${
    m.aguardando_executivo ? `<br>${badge("badge-inferido", "aguardando resposta do Executivo — inferido")}
      <span class="meta">Requerimento aprovado e encaminhado${m.destino ? ` a ${esc(m.destino)}` : ""},
      sem registro posterior no SAPL. Resposta fora do sistema, ou não lançada, não aparece aqui.</span>` : ""}`;
}

function materiaCardHTML(m) {
  return `<div class="item">
    <div class="titulo"><a href="#materia-${m.id}">${esc(m.titulo)}</a></div>
    <div class="data">${fmtData(m.data)} · ${esc(m.tipo)} · autor(es): ${
      esc(m.autores.map(a => a.nome).join(", ") || "não informado")} ${
      m.categorias.map(c => badge(c === "executivo" ? "badge-outro" : "badge-oficial",
        CATEGORIAS[c] || c)).join("")}</div>
    <p>${esc(m.ementa)}</p>
    <p>${situacaoHTML(m)}</p>
    ${m.lei_resultante ? `<p>${badge(m.lei_resultante.nivel === "confirmado" ? "badge-aprovado" : "badge-inferido",
      `virou a Lei ${m.lei_resultante.tipo === "complementar" ? "Complementar " : ""}nº ${m.lei_resultante.numero}/${m.lei_resultante.ano} — vínculo ${m.lei_resultante.nivel}`)}
      <a class="fonte" href="${esc(m.lei_resultante.url)}" target="_blank" rel="noopener">lei no Diário Oficial</a></p>`
      : m.aguardando_publicacao ? `<p>${badge("badge-sem", "aprovado, aguardando publicação localizada no Diário")}</p>` : ""}
    <p class="meta">${m.n_tramitacoes} registro(s) de tramitação · ${m.n_documentos} documento(s) acessório(s) ·
    ${m.n_pareceres} parecer(es) · ${m.n_pautas} vez(es) em pauta
    ${m.texto_original ? ` · <a class="fonte" href="${esc(m.texto_original)}" target="_blank" rel="noopener">texto integral (PDF oficial)</a>` : ""}</p>
  </div>`;
}

let matLimite = 50;
function renderMaterias() {
  const m = M.meta;
  $("#materias-meta").textContent =
    `${m.total_materias} matérias de 2025 e 2026 · ${m.executivo} do Executivo Municipal · ` +
    `${m.sem_vereador_autor} sem vereador como autor · ${m.tramitacoes} registros de tramitação · ` +
    `${m.documentos_acessorios} documentos acessórios · ${m.aguardando_executivo} requerimentos ` +
    `aguardando resposta do Executivo (inferido). Conferido em ${fmtData(m.conferido_em)}.`;
  const tipoSel = $("#mat-tipo");
  if (tipoSel.options.length === 1) {
    [...new Set(M.materias.map(x => x.tipo))].sort().forEach(t => {
      const o = document.createElement("option"); o.value = t; o.textContent = t;
      tipoSel.appendChild(o);
    });
  }
  const desenhar = () => {
    const q = norm($("#mat-q").value.trim());
    const cat = $("#mat-categoria").value, ano = $("#mat-ano").value;
    const sit = $("#mat-situacao").value, tipo = tipoSel.value;
    const filtradas = M.materias.filter(x =>
      (!cat || x.categorias.includes(cat)) && (!ano || x.ano === +ano) &&
      (!tipo || x.tipo === tipo) &&
      (!sit || (sit === "aguardando" ? x.aguardando_executivo : x.situacao_fonte === sit)) &&
      (!q || norm(`${x.titulo} ${x.ementa} ${x.autores.map(a => a.nome).join(" ")}`).includes(q)));
    $("#lista-materias").innerHTML =
      `<p class="meta">${filtradas.length} matéria(s) com esses filtros, das mais recentes para as mais antigas.</p>` +
      filtradas.slice(0, matLimite).map(materiaCardHTML).join("");
    $("#mat-mais").hidden = filtradas.length <= matLimite;
  };
  ["mat-q", "mat-categoria", "mat-ano", "mat-situacao", "mat-tipo"].forEach(id =>
    $("#" + id).addEventListener("input", () => { matLimite = 50; desenhar(); }));
  $("#mat-mais").addEventListener("click", () => { matLimite += 50; desenhar(); });
  desenhar();
}

function carregarDetalhe(ano) {
  if (detalheCache[ano]) return Promise.resolve(detalheCache[ano]);
  const embutido = window["__RADAR_DETALHE_" + ano + "__"];
  const fonte = embutido ? Promise.resolve(embutido)
    : fetch(`materias-detalhe-${ano}.json`).then(r => r.json());
  return fonte.then(d => { detalheCache[ano] = d.detalhe || {}; return detalheCache[ano]; });
}

function renderMateria(id) {
  carregarMaterias().then(() => {
    if (!M) return;
    const m = M.materias.find(x => x.id === id);
    if (!m) return;
    carregarDetalhe(m.ano).then(det => {
      const d = det[String(id)] || {tramitacao: [], documentos: [], pareceres_materias: [], pautas: []};
      const tram = d.tramitacao.length
        ? `<div class="linha-tempo">${d.tramitacao.map(t => `<div class="evento">
            <strong>${fmtData(t.data)} — ${esc(t.status)}</strong>
            ${t.texto ? `<br>${esc(t.texto)}` : ""}
            ${t.origem || t.destino ? `<br><span class="meta">${esc(t.origem || "?")} → ${esc(t.destino || "?")}</span>` : ""}
          </div>`).join("")}</div>`
        : `<p>${badge("badge-sem", "nenhum registro de tramitação no SAPL")}
           A situação acima vem da última votação registrada ou da data de apresentação.
           Andamento não lançado no sistema não aparece aqui.</p>`;
      const pareceresDocs = d.documentos.filter(x => x.parecer);
      const outrosDocs = d.documentos.filter(x => !x.parecer);
      const docHTML = x => `<div class="rep"><strong>${esc(x.tipo)}</strong>${x.nome ? ` — ${esc(x.nome)}` : ""}
        <br><span class="meta">${fmtData(x.data)}${x.autor ? ` · ${esc(x.autor)}` : ""}</span>
        ${x.arquivo ? `<br><a class="fonte" href="${esc(x.arquivo)}" target="_blank" rel="noopener">documento oficial (PDF)</a>` : ""}</div>`;
      const pautas = d.pautas.length ? d.pautas.map(p => `<div class="rep">
        <a href="#sessao-${p.sessao_id}">${esc(p.sessao_titulo)}</a> · ${fmtData(p.data)}
        ${p.observacao ? ` · ${esc(p.observacao)}` : ""}<br>
        ${p.resultado ? badge(norm(p.resultado).startsWith("aprovad") ? "badge-aprovado"
            : norm(p.resultado).startsWith("rejeitad") ? "badge-rejeitado" : "badge-outro", p.resultado)
          : badge("badge-sem", "sem votação registrada")}
        ${p.placar ? `<span class="placar">Placar oficial: ${p.placar.sim} Sim × ${p.placar.nao} Não${
          p.placar.abstencoes ? ` · ${p.placar.abstencoes} abstenção(ões)` : ""}</span>` : ""}
        ${Object.keys(p.votos || {}).length ? `<details><summary>Votos nominais registrados</summary>${
          Object.entries(p.votos).map(([k, lista]) =>
            `<p class="votos-grupo"><strong>${esc(k)} (${lista.length}):</strong> ${esc(lista.join(", "))}</p>`).join("")}</details>` : ""}
        </div>`).join("")
        : "<p>Esta matéria ainda não apareceu em pauta de sessão registrada no SAPL.</p>";
      $("#materia-conteudo").innerHTML = `
        <h2>${esc(m.titulo)}</h2>
        <p class="meta">${esc(m.tipo)} · apresentada em ${fmtData(m.data)} · autor(es):
          ${esc(m.autores.map(a => a.nome).join(", ") || "não informado")}
          ${m.categorias.map(c => badge(c === "executivo" ? "badge-outro" : "badge-oficial",
            CATEGORIAS[c] || c)).join("")}</p>
        <p>${esc(m.ementa)}</p>
        <div class="resumo-box"><p>${situacaoHTML(m)}</p>
        <p class="meta">“Dias sem novo registro” conta desde o último andamento localizado no SAPL.
        O Radar não prevê decisão futura nem data de votação não publicada. Depois da aprovação na Câmara,
        sanção e número final da lei podem não aparecer no SAPL, cujo cadastro de normas não recebe as leis novas.</p></div>
        ${d.lei_resultante ? `<div class="resumo-box">
          <p><strong>Virou a Lei ${d.lei_resultante.tipo === "complementar" ? "Complementar " : ""}nº
          ${d.lei_resultante.numero}/${d.lei_resultante.ano}</strong>
          ${badge(d.lei_resultante.nivel === "confirmado" ? "badge-aprovado" : "badge-inferido",
            "vínculo " + d.lei_resultante.nivel + " pela ementa")}
          ${d.lei_resultante.formula ? ` · ${esc(d.lei_resultante.formula)}` : ""}
          ${d.lei_resultante.data_sancao ? ` em ${fmtData(d.lei_resultante.data_sancao)}` : ""}
          · publicada em ${fmtData(d.lei_resultante.data_publicacao)}${d.lei_resultante.edicao
            ? `, edição nº ${d.lei_resultante.edicao}` : ""} do Diário Oficial.
          <a class="fonte" href="${esc(d.lei_resultante.url)}" target="_blank" rel="noopener">texto da lei no Diário</a></p>
          <p class="meta">A lei publicada não cita o projeto de origem; o vínculo é do Radar, por ementa,
          tipo e datas.${d.lei_resultante.nivel === "provavel"
            ? " Vínculo provável não é fato: confira a ementa na fonte antes de afirmar." : ""}</p></div>`
          : m.aguardando_publicacao ? `<div class="resumo-box"><p>${badge("badge-sem",
            "aprovado, aguardando publicação localizada no Diário Oficial")}
            <span class="meta">Ausência no Diário até a última coleta não prova veto nem arquivamento;
            sanção, veto ou publicação podem estar em curso ou fora do recorte coletado.</span></p></div>` : ""}
        ${(d.audiencias || []).length ? `<h3>Audiência pública sobre esta matéria</h3>
          ${d.audiencias.map(a => `<div class="rep">${a.data_evento ? fmtData(a.data_evento) : ""}
            ${a.hora ? `às ${esc(a.hora)}` : ""}${a.local ? ` · ${esc(a.local)}` : ""}
            <br>${esc(a.tema || "")}
            <br><a class="fonte" href="${esc(a.url)}" target="_blank" rel="noopener">convocação no Diário Oficial</a></div>`).join("")}` : ""}
        <div class="docs">
          ${m.texto_original ? `<a href="${esc(m.texto_original)}" target="_blank" rel="noopener">Texto integral (PDF oficial)</a>`
            : `<span class="indisponivel">Sem texto integral publicado no SAPL</span>`}
          <a href="${esc(m.url)}" target="_blank" rel="noopener">Matéria no SAPL</a>
        </div>
        <h3>Tramitação registrada ${badge("badge-oficial", "dado oficial do SAPL")}</h3>${tram}
        <h3>Pareceres</h3>
        ${pareceresDocs.length ? pareceresDocs.map(docHTML).join("") : ""}
        ${d.pareceres_materias.map(p => `<div class="rep">
          <strong>${esc(p.titulo)}</strong> ${badge("badge-inferido", "vínculo inferido pela ementa")}
          <br><span class="meta">${fmtData(p.data)}${p.autores.length ? ` · ${esc(p.autores.join(", "))}` : ""}</span>
          <br>${esc(p.ementa)}
          <br><a class="fonte" href="#materia-${p.id}">abrir o parecer no Radar</a> ·
          ${p.texto_original ? `<a class="fonte" href="${esc(p.texto_original)}" target="_blank" rel="noopener">texto do parecer (PDF oficial)</a> · ` : ""}
          <a class="fonte" href="${esc(p.url)}" target="_blank" rel="noopener">parecer no SAPL</a></div>`).join("")}
        ${!pareceresDocs.length && !d.pareceres_materias.length
          ? "<p>Nenhum parecer ligado a esta matéria foi localizado no SAPL.</p>" : ""}
        <h3>Documentos acessórios</h3>
        ${outrosDocs.length ? outrosDocs.map(docHTML).join("")
          : "<p>Nenhum outro documento acessório registrado.</p>"}
        <h3>Em pauta e votações</h3>${pautas}`;
      $("#materia").hidden = false;
      $("#materia").scrollIntoView({behavior: "smooth"});
    }).catch(() => {
      $("#materia-conteudo").innerHTML = "<p>Não foi possível carregar o detalhe desta matéria.</p>";
      $("#materia").hidden = false;
    });
  });
}

/* Leis publicadas no Diário Oficial + aprovados aguardando publicação. */
function carregarDiario() {
  if (DI) return Promise.resolve(DI);
  if (!diarioCarregando) {
    const fonte = window.__RADAR_DIARIO__
      ? Promise.resolve(window.__RADAR_DIARIO__)
      : fetch("diario.json").then(r => r.json());
    diarioCarregando = fonte.then(d => { DI = d; renderLeis(); return d; })
      .catch(() => { $("#leis-meta").textContent = "Não foi possível carregar as leis.";
                     diarioCarregando = null; });
  }
  return diarioCarregando;
}

let leiLimite = 50;
function renderLeis() {
  const m = DI.meta;
  $("#leis-meta").textContent =
    `${m.leis} leis publicadas localizadas (${Object.entries(m.leis_por_ano || {})
      .map(([a, n]) => `${n} de ${a}`).join(", ")}) · ${m.vinculos_confirmados} vínculos confirmados · ` +
    `${m.vinculos_provaveis} prováveis · ${m.leis_sem_vinculo} sem vínculo seguro · ` +
    `${m.aguardando_publicacao} projetos aprovados aguardando publicação localizada. ` +
    `Diário conferido até ${fmtData(m.marca_dagua || m.conferido_em)}.`;
  const leiHTML = l => `<div class="item">
    <div class="titulo">Lei ${l.tipo === "complementar" ? "Complementar " : ""}nº ${l.numero}/${l.ano}</div>
    <div class="data">${l.formula ? esc(l.formula) : "publicada"}${l.data_sancao
      ? ` em ${fmtData(l.data_sancao)}` : ""} · Diário de ${fmtData(l.data_publicacao)}${
      l.edicao ? `, edição nº ${l.edicao}` : ""}${l.via_extrato ? " · publicada em extrato de leis" : ""}</div>
    <p>${esc(l.ementa)}</p>
    <p>${l.vinculo
      ? `${badge(l.vinculo.nivel === "confirmado" ? "badge-aprovado" : "badge-inferido",
          "vínculo " + l.vinculo.nivel + " pela ementa")}
         <a class="fonte" href="#materia-${l.vinculo.materia_id}">projeto de origem no Radar</a>`
      : badge("badge-sem", "sem vínculo seguro com projeto do SAPL")}
    · <a class="fonte" href="${esc(l.url)}" target="_blank" rel="noopener">texto no Diário Oficial</a>
    ${(l.erratas || []).map(e => ` · <a class="fonte" href="${esc(e.url)}" target="_blank" rel="noopener">errata</a>`).join("")}
    ${(l.republicacoes || []).length ? ` <span class="meta">(republicada ${l.republicacoes.length} vez(es))</span>` : ""}</p>
  </div>`;
  const aguardHTML = a => `<div class="item">
    <div class="titulo"><a href="#materia-${a.materia_id}">${esc(a.titulo)}</a></div>
    <div class="data">aprovado em ${fmtData(a.data_aprovacao)}${
      a.dias_desde_aprovacao != null ? ` · há ${a.dias_desde_aprovacao} dias` : ""}</div>
    <p>${esc(a.ementa)}</p>
    <p>${badge("badge-sem", "aguardando publicação localizada no Diário")}
    <span class="meta">Ausência no Diário não prova veto nem arquivamento.</span></p>
  </div>`;
  const desenhar = () => {
    const q = norm($("#lei-q").value.trim());
    const ano = $("#lei-ano").value, tipo = $("#lei-tipo").value, vinc = $("#lei-vinculo").value;
    if (vinc === "aguardando") {
      const lista = DI.aguardando_publicacao.filter(a =>
        (!ano || a.ano === +ano) &&
        (!q || norm(`${a.titulo} ${a.ementa}`).includes(q)));
      $("#lista-leis").innerHTML =
        `<p class="meta">${lista.length} projeto(s) aprovado(s) sem lei localizada no Diário, ` +
        `dos mais antigos para os mais recentes.</p>` +
        lista.slice(0, leiLimite).map(aguardHTML).join("");
      $("#lei-mais").hidden = lista.length <= leiLimite;
      return;
    }
    const lista = [...DI.leis].reverse().filter(l =>
      (!ano || l.ano === +ano) && (!tipo || l.tipo === tipo) &&
      (!vinc || (vinc === "sem" ? !l.vinculo : l.vinculo && l.vinculo.nivel === vinc)) &&
      (!q || norm(`${l.numero}/${l.ano} ${l.ementa}`).includes(q)));
    $("#lista-leis").innerHTML =
      `<p class="meta">${lista.length} lei(s) com esses filtros, das mais recentes para as mais antigas.</p>` +
      lista.slice(0, leiLimite).map(leiHTML).join("");
    $("#lei-mais").hidden = lista.length <= leiLimite;
  };
  ["lei-q", "lei-ano", "lei-tipo", "lei-vinculo"].forEach(id =>
    $("#" + id).addEventListener("input", () => { leiLimite = 50; desenhar(); }));
  $("#lei-mais").addEventListener("click", () => { leiLimite += 50; desenhar(); });
  desenhar();
}

/* O SAPL por dentro: números da verificação + comentário do Radar. */
function carregarSapl() {
  if (SP) return Promise.resolve(SP);
  if (!saplCarregando) {
    const fonte = window.__RADAR_SAPL__
      ? Promise.resolve(window.__RADAR_SAPL__)
      : fetch("sapl.json").then(r => r.json());
    saplCarregando = fonte.then(d => { SP = d; renderSapl(); return d; })
      .catch(() => { $("#sapl-meta").textContent = "Não foi possível carregar os contadores.";
                     saplCarregando = null; });
  }
  return saplCarregando;
}

function renderSapl() {
  const d = SP, anos = n => n == null ? "" : ` (${(n / 365).toFixed(1).replace(".", ",")} anos)`;
  $("#sapl-meta").textContent = `Contadores conferidos na verificação de ${fmtData(d.meta.conferido_em)}.`;
  const card = (titulo, fato, comentario) => `<div class="sapl-card">
    <div class="titulo">${esc(titulo)}</div><p>${fato}</p>
    <p>${badge("badge-comentario", "comentário do Radar")} ${comentario}</p></div>`;
  const semAta = d.sessoes_sem_ata || [];
  $("#sapl-conteudo").innerHTML = [
    card("Audiências públicas",
      `Registros no módulo: <strong>${d.audiencias.total}</strong>. Último: <strong>${fmtData(d.audiencias.ultimo_registro)}</strong>,
       há <strong>${d.audiencias.dias_desde} dias</strong>${anos(d.audiencias.dias_desde)}.`,
      `O módulo segue aguardando a próxima audiência cadastrada. Audiências podem até acontecer;
       neste cadastro, não aparecem desde 2018.`),
    card("Leis resultantes",
      `Leis ordinárias cadastradas desde 2022: <strong>${d.leis_ordinarias_desde_2022.total}</strong>;
       complementares: <strong>${d.leis_complementares_desde_2022.total}</strong>.
       Normas de qualquer tipo desde 2025: <strong>${d.normas_desde_2025.total}</strong>, atos da Mesa Diretora.`,
      `Projetos são aprovados, mas as leis novas não entram neste cadastro.
       Quem quiser saber o que virou lei, que procure em outro lugar.`),
    card("Oradores das sessões",
      `Registros históricos de oradores: <strong>${d.oradores.total}</strong>.
       Último localizado: <strong>${fmtData(d.oradores.ultimo_registro)}</strong>,
       há <strong>${d.oradores.dias_desde} dias</strong>${anos(d.oradores.dias_desde)}.`,
      `Quem falou na sessão, o cadastro estruturado não sabe. A ata sabe. O vídeo também.
       O cadastro, não.`),
    card("Expediente estruturado",
      `Matérias de expediente na legislatura atual: <strong>${d.expediente_materias_legislatura}</strong>;
       textos de expediente: <strong>${d.expediente_textos_legislatura}</strong>.`,
      `O expediente existe na reunião e na ata. No módulo próprio, silêncio absoluto.`),
    card("Atas das sessões",
      `Sessões com ata publicada: <strong>${d.sessoes_com_ata} de ${d.total_sessoes}</strong>.
       Sem ata: <strong>${semAta.length}</strong>${semAta.length
         ? ` — ${semAta.map(s => `${esc(s.titulo)} (${fmtData(s.data)}, há ${s.dias_desde} dias)`).join("; ")}` : ""}.`,
      semAta.length
        ? `A reunião já aconteceu; o registro oficial, nem tanto.`
        : `Todas as atas publicadas. Que continue assim — este card existe para comemorar ou cobrar.`),
    card("Frentes parlamentares",
      `Frentes cadastradas: <strong>${d.frentes.total}</strong>.`,
      `Aqui o vazio pode ser verdade: talvez nenhuma frente tenha sido criada.
       Se foi, o cadastro não ficou sabendo.`),
    card("Correspondências, ocorrências e retiradas de pauta",
      `Correspondências: <strong>${d.correspondencias.total}</strong> ·
       ocorrências de sessão: <strong>${d.ocorrencias.total}</strong> ·
       considerações finais: <strong>${d.consideracoes_finais.total}</strong> ·
       retiradas de pauta: <strong>${d.retiradas_pauta.total}</strong>.`,
      `Quatro módulos, zero registros. Ou a Câmara é um relógio suíço sem imprevistos,
       ou esses fatos moram em outro lugar.`),
    card("Parecer e relatoria estruturados",
      `Pareceres no módulo próprio: <strong>${d.parecer_estruturado.total}</strong> ·
       relatorias: <strong>${d.relatoria_estruturada.total}</strong>.`,
      `Os pareceres existem — como documentos acessórios e matérias soltas.
       O módulo feito para eles segue de enfeite.`),
    card("Presença em reunião de comissão",
      `Não é campo estruturado no SAPL; consta só na ata em PDF de cada reunião.`,
      `Quem foi à reunião de comissão, só lendo a ata, uma por uma.
       Transparência em formato de caça ao tesouro.`),
  ].join("");
}

function rotaSessao() {
  const m = location.hash.match(/^#sessao-(\d+)$/);
  const mm = location.hash.match(/^#materia-(\d+)$/);
  if (m) renderSessao(+m[1]);
  else if (mm) renderMateria(+mm[1]);
  else if (location.hash === "#sessoes") carregarSessoes();
  else if (location.hash === "#agenda") carregarAgenda();
  else if (location.hash === "#materias") carregarMaterias();
  else if (location.hash === "#leis") carregarDiario();
  else if (location.hash === "#sapl-por-dentro") carregarSapl();
}

(window.__RADAR_DATA__ ? Promise.resolve(window.__RADAR_DATA__) : fetch("data.json").then(r => r.json())).then(d => {
  D = d;
  $("#meta").textContent = `Dados coletados em ${fmtData(d.meta.coletado_em.slice(0,10))} · ` +
    `${d.meta.total_vereadores} vereadores · ${d.meta.total_sessoes} sessões · ${d.meta.total_propostas} propostas de 2025 e 2026.`;
  $("#metodologia").innerHTML = d.meta.metodologia_html;
  renderLista(); renderRepetidos();
  $("#buscar").addEventListener("click", buscar);
  $("#q").addEventListener("keydown", e => { if (e.key === "Enter") buscar(); });
  $("#voltar").addEventListener("click", () => { $("#ficha").hidden = true; });
  $("#voltar-sessoes").addEventListener("click", () => {
    $("#sessao").hidden = true; location.hash = "sessoes";
  });
  $("#voltar-materias").addEventListener("click", () => {
    $("#materia").hidden = true; location.hash = "materias";
  });
  // Sessões carregam sob demanda: ao chegar na seção, ao clicar no menu
  // ou ao abrir um link direto de sessão.
  if ("IntersectionObserver" in window) {
    [["#sessoes", carregarSessoes], ["#agenda", carregarAgenda],
     ["#materias", carregarMaterias], ["#leis", carregarDiario],
     ["#sapl-por-dentro", carregarSapl]].forEach(([sel, fn]) => {
      new IntersectionObserver((es, obs) => {
        if (es.some(e => e.isIntersecting)) { fn(); obs.disconnect(); }
      }).observe($(sel));
    });
  } else {
    carregarSessoes(); carregarAgenda(); carregarMaterias(); carregarDiario(); carregarSapl();
  }
  window.addEventListener("hashchange", rotaSessao);
  rotaSessao();
}).catch(() => { $("#meta").textContent = "Não foi possível carregar os dados."; });
