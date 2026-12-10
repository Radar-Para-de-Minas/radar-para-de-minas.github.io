"use strict";
const GRUPOS = {
  melhoria: "Pedidos de melhoria nos bairros",
  cobranca: "Perguntas e cobranças",
  homenagem: "Homenagens",
  lei: "Propostas de lei",
  outros: "Outros"
};
let D = null;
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
    <table><tr><th>Data</th><th>Voto</th><th>Matéria</th></tr>${votos}</table></details>`;
  $("#ficha").hidden = false;
  $("#ficha").scrollIntoView({behavior: "smooth"});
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

fetch("data.json").then(r => r.json()).then(d => {
  D = d;
  $("#meta").textContent = `Dados coletados em ${fmtData(d.meta.coletado_em.slice(0,10))} · ` +
    `${d.meta.total_vereadores} vereadores · ${d.meta.total_sessoes} sessões · ${d.meta.total_propostas} propostas de 2025 e 2026.`;
  $("#metodologia").innerHTML = d.meta.metodologia_html;
  renderLista(); renderRepetidos();
  $("#buscar").addEventListener("click", buscar);
  $("#q").addEventListener("keydown", e => { if (e.key === "Enter") buscar(); });
  $("#voltar").addEventListener("click", () => { $("#ficha").hidden = true; });
}).catch(() => { $("#meta").textContent = "Não foi possível carregar os dados."; });
