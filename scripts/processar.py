#!/usr/bin/env python3
"""Transforma dados brutos do SAPL em site/data.json + conferência.
Regra de classificação (mesma para todos), nesta ordem:
1. Homenagens: tipo Moção, ou ementa com aplausos/pesar/congratulação/
   título de cidadão/denominação de logradouro/data comemorativa.
2. Propostas de lei: tipos PLO, PLC, PELO, PRE, PDL, PLDO e emendas/
   substitutivos/subemendas (alteram projeto em tramitação).
3. Perguntas e cobranças: ementa pedindo informações/esclarecimentos,
   convocação, fiscalização ou cobrando providências/explicações.
4. Pedidos de melhoria: Indicação, ou ementa com serviço de bairro
   (limpeza, pavimentação, iluminação, poda, tapa-buraco etc.).
5. Outros: o que não cair acima.
É classificação nossa (estimativa) sobre texto oficial; o tipo oficial
da matéria continua visível no título e na fonte.
"""
import json, os, re, unicodedata, collections, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(ROOT, "dados")
SITE = os.path.join(ROOT, "site")
SAPL = "https://sapl.parademinas.mg.leg.br"

def load(n):
    with open(os.path.join(DADOS, n), encoding="utf-8") as f: return json.load(f)

def norm(s):
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()

HOMENAGEM = ["mocao de aplausos", "aplausos", "pesar", "congratul", "titulo de cidadao",
             "cidadao honorario", "denomina", "da nome", "data comemorativa", "homenagem",
             "voto de louvor", "medalha", "comenda", "honra ao merito",
             "titulo de cidadania", "cidadania para-minense", "institui o dia", "dia municipal",
             "denominacao", "passa a denominar"]
LEI_SIGLAS = {"PLO", "PLC", "PELO", "PRE", "PDL", "PLDO", "EM", "EA", "EMSUP", "ES",
              "SBTS", "SPLC", "SPR", "SEM", "SE"}
COBRANCA = ["informacoes sobre", "solicita informacoes", "requer informacoes", "esclarecimento",
            "convoca", "fiscaliza", "explicacoes", "prestacao de contas", "relatorio detalhado",
            "copia de", "copias de", "documentos relativos", "questiona",
            "informacoes detalhadas", "documentos referentes", "copia da documentacao",
            "encaminhe ao gabinete informacoes", "sejam solicitadas informacoes"]
MELHORIA = ["limpeza", "rocagem", "pavimentacao", "asfalt", "iluminacao", "poda", "tapa-buraco",
            "tapa buraco", "buraco", "calcamento", "meio-fio", "meio fio", "drenagem", "esgoto",
            "coleta de lixo", "lixo", "quebra-molas", "quebra molas", "sinalizacao", "faixa de pedestre",
            "pintura", "reforma", "manutencao", "instalacao de", "construcao de", "revitalizacao",
            "capina", "varricao", "bueiro", "rede pluvial", "patrolamento", "cascalhamento",
            "lampada", "poste", "calcada", "passeio", "ponte", "estrada", "academia ao ar livre",
            "playground", "quadra", "campo de futebol", "cemiterio", "transito", "onibus",
            "ponto de onibus", "agua", "abastecimento", "cata-treco", "entulho", "mato",
            "revitaliz", "galhos", "arvores", "plantio", "retirada de", "desobstrucao",
            "recapeamento", "tapa buracos", "operacao tapa"]

def classificar(sigla, ementa):
    e = norm(ementa)
    if sigla == "MOC" or any(k in e for k in HOMENAGEM): return "homenagem"
    if sigla in LEI_SIGLAS: return "lei"
    if any(k in e for k in COBRANCA): return "cobranca"
    if sigla == "IND" or any(k in e for k in MELHORIA): return "melhoria"
    return "outros"

SERVICOS = [("limpeza/roçagem", ["limpeza", "rocagem", "capina", "varricao", "mato"]),
            ("pavimentação/asfalto", ["pavimentacao", "asfalt", "calcamento", "patrolamento", "cascalhamento"]),
            ("iluminação", ["iluminacao", "lampada", "poste"]),
            ("poda de árvores", ["poda"]),
            ("buraco na via", ["buraco"]),
            ("drenagem/esgoto", ["drenagem", "esgoto", "bueiro", "rede pluvial"]),
            ("lixo/entulho", ["lixo", "entulho", "cata-treco"]),
            ("sinalização/trânsito", ["sinalizacao", "faixa de pedestre", "quebra-molas", "quebra molas"]),
            ("calçada/passeio", ["calcada", "passeio", "meio-fio", "meio fio"])]

LOCAL_RE = re.compile(
    r"\b(rua|avenida|av\.|travessa|alameda|praca|estrada|rodovia|bairro|comunidade|distrito)\s+"
    r"([A-ZÀ-Ú][\wÀ-ú'’.-]*(?:\s+(?:de|da|do|das|dos|e)\s+[\wÀ-ú'’.-]+|\s+[A-ZÀ-Ú][\wÀ-ú'’.-]*|\s+\d+){0,4})")

def locais(ementa):
    out = []
    for m in LOCAL_RE.finditer(ementa or ""):
        tipo = norm(m.group(1)).replace("av.", "avenida").replace("praca", "praça")
        nome = re.sub(r"\s+", " ", m.group(2)).strip(" ,.;:")
        # corta caudas comuns
        nome = re.split(r"\s+(?:que|para|com|sem|onde|localizad\w*|situad\w*|em frente|proximo|próximo)\b", nome)[0].strip()
        if len(nome) >= 3 and norm(nome) not in ("municipal", "de obras"):
            out.append(f"{tipo} {nome}")
    return out

def main():
    meta_coleta = load("coleta-meta.json")
    mandatos = load("mandatos.json"); parlamentares = {p["id"]: p for p in load("parlamentares.json")}
    partidos = {p["id"]: p["sigla"] for p in load("partidos.json")}
    filiacoes = load("filiacoes.json")
    tipos = {t["id"]: t for t in load("tipos-materia.json")}
    sessoes = sorted(load("sessoes.json"), key=lambda s: s["data_inicio"])
    materias = load("materias-2025-2026.json")
    autorias = load("autorias.json")
    mapa = {int(k): v for k, v in load("mapa-parlamentar-autor.json").items()}
    autor_para_parl = {v: k for k, v in mapa.items()}
    presencas = load("presencas.json"); pres_od = load("presencas-ordem-dia.json")
    justs = load("justificativas.json"); votos = load("votos.json")

    partido_de = {}
    for f in filiacoes:
        if not f.get("data_desfiliacao"):
            partido_de[f["parlamentar"]] = partidos.get(f["partido"], "?")

    sessao_ids = [s["id"] for s in sessoes]
    sessao_set = set(sessao_ids)
    pres_por = collections.defaultdict(set); od_por = collections.defaultdict(set)
    pres_por_sessao = collections.Counter()
    for p in presencas:
        if p["sessao_plenaria"] in sessao_set:
            pres_por[p["parlamentar"]].add(p["sessao_plenaria"]); pres_por_sessao[p["sessao_plenaria"]] += 1
    for p in pres_od:
        if p["sessao_plenaria"] in sessao_set:
            od_por[p["parlamentar"]].add(p["sessao_plenaria"])
    just_por = collections.defaultdict(set)
    for j in justs:
        if j.get("sessao_plenaria") in sessao_set:
            just_por[j["parlamentar"]].add(j["sessao_plenaria"])
    # sessões sem nenhuma presença registrada: fora da régua (dado ausente não é falta)
    sessoes_com_lista = [s for s in sessoes if pres_por_sessao[s["id"]] > 0]
    total_regua = len(sessoes_com_lista)

    primeiro_autor = {}
    for a in autorias:
        if a.get("primeiro_autor"):
            primeiro_autor[a["materia"]] = autor_para_parl.get(a["autor"])

    propostas = []
    for m in materias:
        autores_parl = [autor_para_parl[a] for a in m.get("autores", []) if a in autor_para_parl]
        if not autores_parl:
            continue  # só matérias com ao menos um dos 17 como autor
        sigla = tipos.get(m["tipo"], {}).get("sigla", "?")
        propostas.append({
            "id": m["id"], "titulo": m["__str__"], "tipo_sigla": sigla,
            "ano": m["ano"], "numero": m["numero"], "data": m.get("data_apresentacao"),
            "ementa": (m.get("ementa") or "").strip(),
            "grupo": classificar(sigla, m.get("ementa")),
            "autores": autores_parl,
            "primeiro_autor": primeiro_autor.get(m["id"]),
            "url": f"{SAPL}/materia/{m['id']}",
        })
    propostas.sort(key=lambda p: (p["data"] or "", p["id"]), reverse=True)
    nome_de = {pid: parlamentares[pid]["nome_parlamentar"] for pid in parlamentares}
    for p in propostas:
        p["autores_nomes"] = [nome_de[a] for a in p["autores"]]

    votos_por = collections.defaultdict(list)
    for v in votos:
        votos_por[v["parlamentar"]].append(v)

    vereadores = []
    for mand in mandatos:
        pid = mand["parlamentar"]; parl = parlamentares[pid]
        presentes = len([s for s in sessoes_com_lista if s["id"] in pres_por[pid]])
        ausentes = [s["id"] for s in sessoes_com_lista if s["id"] not in pres_por[pid]]
        justificadas = len([s for s in ausentes if s in just_por[pid]])
        vs = sorted(votos_por[pid], key=lambda x: x["data_hora"], reverse=True)
        cont = collections.Counter(v["voto"] for v in vs)
        props_v = [p for p in propostas if pid in p["autores"]]
        vereadores.append({
            "id": pid, "nome": parl["nome_parlamentar"], "partido": partido_de.get(pid, "?"),
            "url": f"{SAPL}/parlamentar/{pid}",
            "presenca": {"presentes": presentes, "total": total_regua,
                         "justificadas": justificadas,
                         "sem_justificativa": len(ausentes) - justificadas,
                         "ordem_dia": len([s for s in sessoes_com_lista if s["id"] in od_por[pid]])},
            "total_propostas": len(props_v),
            "propostas_por_grupo": dict(collections.Counter(p["grupo"] for p in props_v)),
            "votos": {"total": len(vs), "sim": cont.get("Sim", 0), "nao": cont.get("Não", 0),
                      "nao_votou": cont.get("Não Votou", 0)},
            "votos_recentes": [{"data": v["data_hora"][:10], "voto": v["voto"],
                                "materia": re.sub(r"^Votação:.*?-\s*", "", v["__str__"]).split(" - Votação:")[0]}
                               for v in vs[:50]],
        })
    vereadores.sort(key=lambda v: norm(v["nome"]))

    # pedidos repetidos: mesmo local citado + mesmo tipo de serviço, 3+ vezes
    grupos_rep = collections.defaultdict(list)
    for p in propostas:
        if p["grupo"] != "melhoria": continue
        e = norm(p["ementa"])
        serv = next((nome for nome, ks in SERVICOS if any(k in e for k in ks)), None)
        if not serv: continue
        for loc in set(locais(p["ementa"])):
            grupos_rep[(norm(loc), serv)].append((loc, p))
    repetidos = []
    for (loc_norm, serv), lst in grupos_rep.items():
        ids = sorted({p["id"] for _, p in lst})
        if len(ids) >= 3:
            datas = sorted({p["data"] for _, p in lst if p["data"]})
            repetidos.append({"local": lst[0][0], "servico": serv, "count": len(ids),
                              "datas": datas, "proposta_ids": ids})
    repetidos.sort(key=lambda r: -r["count"])

    metodologia = """<ul>
<li><strong>Fonte única:</strong> API pública do SAPL da Câmara. Cada número tem link para a fonte oficial.</li>
<li><strong>Presença (conta nossa sobre dado oficial):</strong> sessões da legislatura atual com lista de presença registrada;
presente = nome na lista oficial da sessão. Ausência é cruzada com justificativa registrada.
Sessão sem lista não conta como falta de ninguém.</li>
<li><strong>Propostas:</strong> matérias de 2025 e 2026 em que o vereador aparece como autor, sozinho ou com outros.
Coautoria conta para cada autor; por isso a soma dos vereadores é maior que o total de propostas.</li>
<li><strong>Grupos de propostas (classificação nossa, estimativa):</strong> mesma regra para todos, sobre o tipo oficial
e o texto da ementa: homenagens; propostas de lei; perguntas e cobranças; pedidos de melhoria; outros.
Pode haver erro de classificação; o texto oficial está em cada proposta.</li>
<li><strong>Votos:</strong> só voto nominal registrado. Votação simbólica/em bloco pode não gerar voto individual.</li>
<li><strong>Busca por bairro/rua e pedidos repetidos (conta nossa):</strong> leem o texto da ementa, pois bairro/rua
não é campo separado no SAPL. Pedido repetido não prova que a Prefeitura ignorou.</li>
<li><strong>Contato:</strong> nenhum telefone ou e-mail pessoal é publicado aqui.</li>
</ul>"""

    data = {
        "meta": {"coletado_em": meta_coleta["coletado_em"],
                 "total_vereadores": len(vereadores), "total_sessoes": total_regua,
                 "sessoes_inicio": sessoes_com_lista[0]["data_inicio"] if sessoes_com_lista else None,
                 "sessoes_fim": sessoes_com_lista[-1]["data_inicio"] if sessoes_com_lista else None,
                 "total_propostas": len(propostas),
                 "url_sessoes": f"{SAPL}/sessao/pesquisar-sessao",
                 "metodologia_html": metodologia},
        "vereadores": vereadores, "propostas": propostas, "repetidos": repetidos[:60],
    }
    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

    resumo = {
        "vereadores": len(vereadores), "sessoes_total_api": len(sessoes),
        "sessoes_com_lista_presenca": total_regua,
        "sessoes_sem_lista": [s["id"] for s in sessoes if pres_por_sessao[s["id"]] == 0],
        "materias_2025_2026_api": len(materias), "propostas_com_autor_dos_17": len(propostas),
        "grupos": dict(collections.Counter(p["grupo"] for p in propostas)),
        "tipos": dict(collections.Counter(p["tipo_sigla"] for p in propostas).most_common()),
        "votos_total": sum(v["votos"]["total"] for v in vereadores),
        "repetidos_3mais": len(repetidos),
        "por_vereador": [{k: v[k] for k in ("nome", "partido", "presenca", "total_propostas", "propostas_por_grupo", "votos")} for v in vereadores],
    }
    with open(os.path.join(DADOS, "processado-resumo.json"), "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in resumo.items() if k != "por_vereador"}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
