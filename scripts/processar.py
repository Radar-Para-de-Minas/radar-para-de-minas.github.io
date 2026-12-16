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
import json, os, re, sys, time, unicodedata, collections, datetime, html as html_mod
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atas as atas_mod
import diario_vinculo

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

TIPO_VOTACAO = {1: "Simbólica", 2: "Nominal", 3: "Secreta"}
UA_ATAS = "RadarParaDeMinas/0.1 (projeto cidadao; dados publicos SAPL; coleta moderada)"


def _load_opt(nome, padrao):
    try:
        return load(nome)
    except (OSError, ValueError):
        return padrao


def _trechos_atas(sessoes):
    """Trechos das atas com cache: reaproveita o cache local e os trechos
    já publicados em site/sessoes.json; baixa só atas novas/alteradas,
    das mais recentes para as mais antigas, até o limite por execução
    (RADAR_ATAS_LIMITE, padrão 25). Falha num PDF não quebra o robô."""
    cache = _load_opt("atas-cache.json", {})
    anterior = {}
    try:
        with open(os.path.join(SITE, "sessoes.json"), encoding="utf-8") as f:
            for s in json.load(f).get("sessoes", []):
                ata = s.get("ata") or {}
                if ata.get("status") == "extraida" and s.get("ata_url"):
                    anterior[s["id"]] = {"ata_url": s["ata_url"], "secoes": ata.get("secoes", []),
                                         "truncado": ata.get("truncado", False)}
    except (OSError, ValueError):
        pass
    limite = int(os.environ.get("RADAR_ATAS_LIMITE", "25"))
    resultado, baixadas = {}, 0
    for s in sorted(sessoes, key=lambda x: x["data_inicio"], reverse=True):
        url = s.get("upload_ata")
        if not url:
            resultado[s["id"]] = {"status": "sem_ata", "secoes": [], "truncado": False}
            continue
        url = url.replace("http://", "https://", 1)
        guardado = cache.get(str(s["id"])) or anterior.get(s["id"])
        if guardado and guardado.get("ata_url") == url and guardado.get("secoes"):
            resultado[s["id"]] = {"status": "extraida", "secoes": guardado["secoes"],
                                  "truncado": guardado.get("truncado", False)}
            cache[str(s["id"])] = {"ata_url": url, "secoes": guardado["secoes"],
                                   "truncado": guardado.get("truncado", False)}
            continue
        if baixadas >= limite:
            resultado[s["id"]] = {"status": "nao_extraida", "secoes": [], "truncado": False}
            continue
        baixadas += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA_ATAS})
            with urllib.request.urlopen(req, timeout=60) as r:
                pdf = r.read()
            secoes, truncado = atas_mod.secoes_da_ata(atas_mod.extrair_texto(pdf))
            resultado[s["id"]] = {"status": "extraida", "secoes": secoes, "truncado": truncado}
            cache[str(s["id"])] = {"ata_url": url, "secoes": secoes, "truncado": truncado}
            print(f"ata sessão {s['id']}: {len(secoes)} trechos extraídos")
        except Exception as e:  # PDF fora do ar/formato novo: segue sem travar
            print(f"ata sessão {s['id']}: não extraída ({e})", file=sys.stderr)
            resultado[s["id"]] = {"status": "falhou", "secoes": [], "truncado": False}
        time.sleep(0.35)
    with open(os.path.join(DADOS, "atas-cache.json"), "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    return resultado


def montar_sessoes(sessoes, tipos_sessao, materias, autores_todos, nome_de, parl_ids,
                   presencas, pres_od, justs, votos, meta_coleta):
    """site/sessoes.json: pauta, decisões, votos, presença, mesa,
    documentos e trechos da ata, sessão a sessão."""
    sessao_set = {s["id"] for s in sessoes}
    materia_por_id = {m["id"]: m for m in materias}
    autor_nome = {a["id"]: (a.get("nome") or a.get("__str__") or "").strip()
                  for a in autores_todos}
    cargo_nome = {c["id"]: c.get("descricao") or c.get("__str__")
                  for c in _load_opt("cargos-mesa.json", [])}
    resultado_nome = {t["id"]: t.get("nome") or t.get("__str__")
                      for t in _load_opt("tipos-resultado-votacao.json", [])}
    tipo_sessao_nome = {t["id"]: t.get("nome") for t in tipos_sessao}

    registros_por_item = collections.defaultdict(list)
    for r in _load_opt("registros-votacao.json", []):
        chave = ("ordem", r["ordem"]) if r.get("ordem") else (
            ("expediente", r["expediente"]) if r.get("expediente") else None)
        if chave:
            registros_por_item[chave].append(r)
    votos_por_item = collections.defaultdict(list)
    for v in votos:
        chave = ("ordem", v["ordem"]) if v.get("ordem") else (
            ("expediente", v["expediente"]) if v.get("expediente") else None)
        if chave:
            votos_por_item[chave].append(v)

    def item_json(it, fonte):
        m = materia_por_id.get(it.get("materia"), {})
        regs = sorted(registros_por_item.get((fonte, it["id"]), []),
                      key=lambda r: r.get("data_hora") or "")
        reg = regs[-1] if regs else None
        resultado = (resultado_nome.get(reg.get("tipo_resultado_votacao")) if reg else None) \
            or (it.get("resultado") or "").strip() or None
        votos_item = collections.defaultdict(list)
        for v in votos_por_item.get((fonte, it["id"]), []):
            if v["parlamentar"] in nome_de:
                votos_item[v["voto"]].append(nome_de[v["parlamentar"]])
        return {
            "id": it["id"], "fonte": fonte, "numero_ordem": it.get("numero_ordem"),
            "materia_id": it.get("materia"),
            "titulo": m.get("__str__") or re.sub(r"^Ordem do Dia/Expediente: \d+ - ", "",
                                                 it.get("__str__", "")).split(" em ")[0],
            "ementa": (m.get("ementa") or "").strip(),
            "autores": [autor_nome[a] for a in m.get("autores", []) if autor_nome.get(a)],
            "observacao": (it.get("observacao") or "").strip(),
            "tipo_votacao": TIPO_VOTACAO.get(it.get("tipo_votacao"),
                                             f"Tipo {it.get('tipo_votacao')} (código do SAPL)"),
            "resultado": resultado,
            "registros": len(regs),
            "placar": ({"sim": reg.get("numero_votos_sim"), "nao": reg.get("numero_votos_nao"),
                        "abstencoes": reg.get("numero_abstencoes")} if reg else None),
            "registro_observacao": (reg.get("observacao") or "").strip() if reg else "",
            "data_hora_votacao": reg.get("data_hora") if reg else None,
            "votos": {k: sorted(v) for k, v in votos_item.items()},
            "url_item": f"{SAPL}/sessao/{'ordemdia' if fonte == 'ordem' else 'expedientemateria'}/{it['id']}",
            "url_materia": f"{SAPL}/materia/{it['materia']}" if it.get("materia") else None,
        }

    itens_por_sessao = collections.defaultdict(list)
    vistos = set()
    for fonte, arquivo in (("ordem", "ordem-dia.json"),
                           ("expediente", "expediente-materia.json")):
        for it in _load_opt(arquivo, []):
            if it.get("sessao_plenaria") in sessao_set and (fonte, it["id"]) not in vistos:
                vistos.add((fonte, it["id"]))
                itens_por_sessao[it["sessao_plenaria"]].append(item_json(it, fonte))
    for lst in itens_por_sessao.values():
        lst.sort(key=lambda x: (x["fonte"] != "expediente", x["numero_ordem"] or 0, x["id"]))

    textos_exp = collections.defaultdict(list)
    for e in _load_opt("expediente-sessao.json", []):
        if e.get("sessao_plenaria") in sessao_set:
            texto = re.sub(r"<[^>]+>", " ", e.get("conteudo") or "")
            texto = re.sub(r"\s+", " ", texto).strip()
            if texto:
                textos_exp[e["sessao_plenaria"]].append(
                    {"titulo": e.get("__str__"), "texto": texto})

    pres_por_sessao = collections.defaultdict(set)
    for p in presencas:
        if p["sessao_plenaria"] in sessao_set and p["parlamentar"] in nome_de:
            pres_por_sessao[p["sessao_plenaria"]].add(p["parlamentar"])
    od_por_sessao = collections.defaultdict(set)
    for p in pres_od:
        if p["sessao_plenaria"] in sessao_set and p["parlamentar"] in nome_de:
            od_por_sessao[p["sessao_plenaria"]].add(p["parlamentar"])
    just_por_sessao = collections.defaultdict(dict)
    for j in justs:
        if j.get("sessao_plenaria") in sessao_set and j["parlamentar"] in nome_de:
            just_por_sessao[j["sessao_plenaria"]][j["parlamentar"]] = \
                (j.get("observacao") or "").strip()
    mesa_por_sessao = collections.defaultdict(list)
    for mi in _load_opt("mesa.json", []):
        if mi.get("sessao_plenaria") in sessao_set and mi["parlamentar"] in nome_de:
            mesa_por_sessao[mi["sessao_plenaria"]].append(
                {"cargo": cargo_nome.get(mi["cargo"], f"Cargo {mi['cargo']}"),
                 "nome": nome_de[mi["parlamentar"]], "_ordem": mi["cargo"]})
    for lst in mesa_por_sessao.values():
        lst.sort(key=lambda x: x.pop("_ordem"))

    trechos = _trechos_atas(sessoes)
    saida = []
    for s in sorted(sessoes, key=lambda x: (x["data_inicio"], x["id"]), reverse=True):
        itens = itens_por_sessao.get(s["id"], [])
        presentes = pres_por_sessao.get(s["id"], set())
        presentes_od = od_por_sessao.get(s["id"], set())
        ausentes = [pid for pid in parl_ids if pid not in presentes]
        cont = collections.Counter()
        for it in itens:
            r = norm(it["resultado"] or "")
            cont["aprovados" if r.startswith("aprovad") else
                 "rejeitados" if r.startswith("rejeitad") else
                 "outro_resultado" if it["resultado"] else "sem_registro"] += 1
        ata_url = (s.get("upload_ata") or "").replace("http://", "https://", 1) or None
        saida.append({
            "id": s["id"], "titulo": s["__str__"], "numero": s.get("numero"),
            "tipo": tipo_sessao_nome.get(s.get("tipo")) or s["__str__"].split(" da ")[0],
            "data": s["data_inicio"], "hora_inicio": s.get("hora_inicio"),
            "hora_fim": s.get("hora_fim"),
            "url": f"{SAPL}/sessao/{s['id']}",
            "pauta_pdf": f"{SAPL}/sessao/pauta-sessao/{s['id']}/pdf",
            "resumo_pdf": f"{SAPL}/relatorios/{s['id']}/sessao-plenaria-pdf",
            "ata_url": ata_url,
            "upload_pauta": (s.get("upload_pauta") or "").replace("http://", "https://", 1) or None,
            "video": s.get("url_video") or None,
            "presenca": {
                "presentes": sorted(nome_de[p] for p in presentes),
                "ausentes_justificados": [
                    {"nome": nome_de[p], "observacao": just_por_sessao[s["id"]][p]}
                    for p in ausentes if p in just_por_sessao[s["id"]]],
                "ausentes_sem_justificativa": sorted(
                    nome_de[p] for p in ausentes if p not in just_por_sessao[s["id"]]),
                "ordem_dia_presentes": sorted(nome_de[p] for p in presentes_od),
                "ordem_dia_ausentes": sorted(nome_de[p] for p in parl_ids
                                              if p not in presentes_od),
            },
            "mesa": mesa_por_sessao.get(s["id"], []),
            "itens": itens,
            "expediente_textos": textos_exp.get(s["id"], []),
            "ata": trechos.get(s["id"], {"status": "sem_ata", "secoes": [], "truncado": False}),
            "resumo": {
                "itens": len(itens), "aprovados": cont["aprovados"],
                "rejeitados": cont["rejeitados"], "outro_resultado": cont["outro_resultado"],
                "sem_registro": cont["sem_registro"],
                "registros": sum(it["registros"] for it in itens),
                "votos_nominais": sum(len(v) for it in itens for v in it["votos"].values()),
                "presentes": len(presentes), "presentes_ordem_dia": len(presentes_od),
            },
        })
    dados = {
        "meta": {
            "coletado_em": meta_coleta["coletado_em"],
            "total_sessoes": len(saida),
            "total_itens": sum(s["resumo"]["itens"] for s in saida),
            "total_registros": sum(s["resumo"]["registros"] for s in saida),
            "total_votos_nominais": sum(s["resumo"]["votos_nominais"] for s in saida),
            "atas_publicadas": sum(1 for s in saida if s["ata_url"]),
            "atas_extraidas": sum(1 for s in saida if s["ata"]["status"] == "extraida"),
            "videos": sum(1 for s in saida if s["video"]),
        },
        "sessoes": saida,
    }
    with open(os.path.join(SITE, "sessoes.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    print("sessoes.json:", json.dumps(dados["meta"], ensure_ascii=False))
    return dados["meta"]


def _diario_bruto():
    """Publicações do Diário: dados/diario.json da coleta; se a coleta
    falhou, reaproveita o site/diario.json já publicado (cache)."""
    for caminho in (os.path.join(DADOS, "diario.json"),
                    os.path.join(SITE, "diario.json")):
        try:
            with open(caminho, encoding="utf-8") as f:
                dados = json.load(f)
            if dados.get("publicacoes"):
                return dados
        except (OSError, ValueError):
            continue
    return {"meta": {"status": "sem_dados"}, "publicacoes": []}


def _audiencias_diario(materias, tipos):
    """Audiências convocadas no Diário, com errata de horário aplicada
    e vínculo explícito ao projeto citado no edital."""
    diario = _diario_bruto()
    sigla_de = {tid: t.get("sigla", "?") for tid, t in tipos.items()}
    por_ref = {}
    for m in materias:
        por_ref.setdefault((sigla_de.get(m["tipo"]), m["numero"], m["ano"]), m["id"])
    erratas = [p for p in diario["publicacoes"] if p.get("errata")]
    audiencias = []
    for p in diario["publicacoes"]:
        if not p.get("audiencia"):
            continue
        a = dict(p["audiencia"])
        for e in erratas:
            ref = (e["errata"].get("audiencia_ref") or {})
            if (a.get("edital") and ref.get("numero") == a["edital"]["numero"]
                    and ref.get("ano") == a["edital"]["ano"]
                    and e["errata"].get("hora_corrigida")):
                a["hora_original"] = a.get("hora")
                a["hora"] = e["errata"]["hora_corrigida"]
                a["errata_url"] = e["url"]
        projeto_id = None
        citado = a.get("projeto_citado") or {}
        if citado:
            siglas = [citado["sigla"]] if citado.get("sigla") else ["PLO", "PLC"]
            achados = [por_ref[(sg, citado["numero"], citado["ano"])]
                       for sg in siglas
                       if (sg, citado["numero"], citado["ano"]) in por_ref]
            if len(achados) == 1:
                projeto_id = achados[0]
        audiencias.append({
            "id": p["id"], "titulo": p["titulo"], "orgao": p.get("orgao"),
            "tema": a.get("tema"), "data_evento": a.get("data_evento"),
            "hora": a.get("hora"), "hora_original": a.get("hora_original"),
            "local": a.get("local"), "edital": a.get("edital"),
            "projeto_citado": citado or None, "materia_id": projeto_id,
            "data_publicacao": p.get("data_publicacao"),
            "edicao": p.get("edicao"), "url": p["url"],
            "errata_url": a.get("errata_url"),
        })
    audiencias.sort(key=lambda a: (a["data_evento"] or "9999", a["hora"] or ""))
    return audiencias


def montar_agenda(sessoes, nome_de, meta_coleta, materias=None, tipos=None):
    """site/agenda.json: próximas sessões cadastradas, comissões e
    reuniões de comissões (futuras e recentes), só do SAPL."""
    hoje = meta_coleta["coletado_em"][:10]
    comissoes = {c["id"]: c for c in _load_opt("comissoes.json", [])}
    composicao_comissao = {c["id"]: c["comissao"]
                           for c in _load_opt("composicoes.json", [])}
    cargo_nome = {c["id"]: c.get("nome") for c in _load_opt("cargos-comissao.json", [])}

    reunioes = []
    for r in _load_opt("reunioes-comissoes.json", []):
        com = comissoes.get(r.get("comissao"), {})
        reunioes.append({
            "id": r["id"], "comissao_id": r.get("comissao"),
            "comissao": com.get("__str__") or f"Comissão {r.get('comissao')}",
            "sigla": com.get("sigla"), "numero": r.get("numero"),
            "tema": (r.get("tema") or "").strip(), "data": r.get("data"),
            "hora_inicio": (r.get("hora_inicio") or "")[:5] or None,
            "hora_fim": (r.get("hora_fim") or "")[:5] or None,
            "local": (r.get("local_reuniao") or "").strip(),
            "pauta_url": (r.get("upload_pauta") or "").replace("http://", "https://", 1) or None,
            "ata_url": (r.get("upload_ata") or "").replace("http://", "https://", 1) or None,
            "video": r.get("url_video") or None,
            "url": f"{SAPL}/comissao/reuniao/{r['id']}",
        })
    reunioes.sort(key=lambda r: (r["data"] or "", r["hora_inicio"] or ""), reverse=True)

    participacoes = []
    for p in _load_opt("participacoes-comissoes.json", []):
        cid = composicao_comissao.get(p.get("composicao"))
        if cid is None or p["parlamentar"] not in nome_de:
            continue
        participacoes.append({
            "parlamentar_id": p["parlamentar"], "nome": nome_de[p["parlamentar"]],
            "comissao_id": cid,
            "comissao": comissoes.get(cid, {}).get("__str__") or f"Comissão {cid}",
            "sigla": comissoes.get(cid, {}).get("sigla"),
            "cargo": cargo_nome.get(p.get("cargo"), f"Cargo {p.get('cargo')}"),
            "titular": bool(p.get("titular")),
            "desde": p.get("data_designacao"), "ate": p.get("data_desligamento"),
        })

    reunioes_por_comissao = collections.Counter(r["comissao_id"] for r in reunioes)
    comissoes_saida = []
    for cid, com in comissoes.items():
        membros = [p for p in participacoes if p["comissao_id"] == cid
                   and (not p["ate"] or p["ate"] >= hoje)]
        if not membros and not reunioes_por_comissao.get(cid):
            continue
        comissoes_saida.append({
            "id": cid, "sigla": com.get("sigla"), "nome": com.get("nome"),
            "titulo": com.get("__str__"), "url": f"{SAPL}/comissao/{cid}",
            "finalidade": (com.get("finalidade") or "").strip(),
            "local_reuniao": (com.get("local_reuniao") or "").strip(),
            "periodicidade": (com.get("agenda_reuniao") or "").strip(),
            "ativa": bool(com.get("ativa")),
            "membros": sorted(membros, key=lambda p: (not p["titular"], p["nome"])),
            "reunioes_total": reunioes_por_comissao.get(cid, 0),
            "ultima_reuniao": next((r["data"] for r in reunioes
                                    if r["comissao_id"] == cid), None),
        })
    comissoes_saida.sort(key=lambda c: norm(c["titulo"] or ""))

    def sessao_ref(s):
        return {"id": s["id"], "titulo": s["__str__"], "data": s["data_inicio"],
                "hora_inicio": s.get("hora_inicio"), "hora_fim": s.get("hora_fim"),
                "url": f"{SAPL}/sessao/{s['id']}",
                "pauta_pdf": f"{SAPL}/sessao/pauta-sessao/{s['id']}/pdf"}

    ordenadas = sorted(sessoes, key=lambda s: (s["data_inicio"], s["id"]))
    dados = {
        "meta": {
            "coletado_em": meta_coleta["coletado_em"], "conferido_em": hoje,
            "total_comissoes": len(comissoes_saida),
            "total_reunioes_comissoes": len(reunioes),
            "reunioes_com_pauta": sum(1 for r in reunioes if r["pauta_url"]),
            "reunioes_com_ata": sum(1 for r in reunioes if r["ata_url"]),
            "proximas_sessoes": sum(1 for s in ordenadas if s["data_inicio"] > hoje),
            "reunioes_futuras": sum(1 for r in reunioes if (r["data"] or "") > hoje),
            "audiencias_diario": len(_audiencias_diario(materias or [], tipos or {})),
            "audiencias_futuras": sum(
                1 for a in _audiencias_diario(materias or [], tipos or {})
                if (a["data_evento"] or "") >= hoje),
            "site_oficial": "https://www.parademinas.mg.leg.br/",
        },
        "audiencias": _audiencias_diario(materias or [], tipos or {}),
        "proximas_sessoes": [sessao_ref(s) for s in ordenadas if s["data_inicio"] > hoje],
        "sessoes_recentes": [sessao_ref(s) for s in ordenadas if s["data_inicio"] <= hoje][-5:][::-1],
        "reunioes_futuras": [r for r in reunioes if (r["data"] or "") > hoje][::-1],
        "reunioes_recentes": [r for r in reunioes if (r["data"] or "") <= hoje][:30],
        "reunioes": reunioes,
        "comissoes": comissoes_saida,
        "participacoes": participacoes,
        "bancadas": [{"id": b["id"], "nome": b.get("nome"),
                      "descricao": (b.get("descricao") or "").strip(),
                      "data_criacao": b.get("data_criacao"),
                      "data_extincao": b.get("data_extincao")}
                     for b in _load_opt("bancadas.json", [])],
        "blocos": [{"id": b["id"], "nome": b.get("nome"),
                    "descricao": (b.get("descricao") or "").strip(),
                    "data_criacao": b.get("data_criacao"),
                    "data_extincao": b.get("data_extincao"),
                    "partidos": b.get("partidos", [])}
                   for b in _load_opt("blocos.json", [])
                   if not b.get("data_extincao") or b["data_extincao"] >= hoje],
    }
    with open(os.path.join(SITE, "agenda.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    print("agenda.json:", json.dumps(dados["meta"], ensure_ascii=False))
    return dados["meta"]



# ---------- Dados vivos: matérias, tramitação, SAPL por dentro ----------
UNIDADES_EXECUTIVO = {16, 89, 17, 21, 22, 23, 24, 25, 26, 27, 29, 40, 52, 53}
CATEGORIA_AUTOR = {1: "vereador", 2: "comissao", 3: "bancada", 5: "outros",
                   6: "executivo", 7: "mesa", 9: "orgao", 12: "bloco",
                   14: "procuradoria", 20: "comissao", 22: "comissao",
                   23: "camara_junior"}
REF_RE = re.compile(
    r"(projeto de lei complementar|projeto de lei ordinaria|projeto de lei|"
    r"projeto de resolucao|proposta de emenda a lei organica|mocao|"
    r"requerimento|emenda|substitutivo|veto integral|veto parcial)"
    r"[^0-9]{0,20}n?[ºo.]?\s*(\d+)\s*/\s*(20\d\d)", re.I)
REF_TIPOS = {"projeto de lei complementar": ["PLC"], "projeto de lei ordinaria": ["PLO"],
             "projeto de lei": ["PLO", "PLC"], "projeto de resolucao": ["PRE"],
             "proposta de emenda a lei organica": ["PELO"], "mocao": ["MOC"],
             "requerimento": ["REQ"], "emenda": ["EM", "EA"], "substitutivo": ["SBTS", "SPLC"],
             "veto integral": ["VETI"], "veto parcial": ["VETP"]}

def _dias(desde, hoje):
    try:
        return (datetime.date.fromisoformat(hoje) - datetime.date.fromisoformat(desde)).days
    except (TypeError, ValueError):
        return None

def _leis_diario():
    """Leis publicadas no Diário, deduplicadas: republicação e anexo não
    viram lei nova; errata que renumera (ex.: 7.121→7.122/2025) corrige
    o registro. Retorna (leis, erratas, conflitos, lacunas)."""
    diario = _diario_bruto()
    registros = []
    for p in diario["publicacoes"]:
        itens = ([p["lei"]] if p.get("lei") else []) + p.get("leis_extrato", [])
        for lei in itens:
            registros.append({
                **lei, "publicacao_id": p["id"], "titulo_publicacao": p["titulo"],
                "orgao": p.get("orgao"), "data_publicacao": p.get("data_publicacao"),
                "edicao": p.get("edicao"), "url": p["url"],
                "anexo": norm(p["titulo"]).startswith(("anexo", "inteiro teor")),
                "republicacoes": [], "anexos": [], "erratas": [],
            })
    registros.sort(key=lambda r: (r["data_publicacao"] or "", r["publicacao_id"]))
    erratas = [p for p in diario["publicacoes"] if p.get("errata")]
    # errata de renumeração: onde se lê Lei X, leia-se Lei Y
    for e in erratas:
        citadas = e["errata"].get("leis_citadas", [])
        if len(citadas) < 2 or "leia-se" not in norm(e["errata"].get("trecho")):
            continue
        antiga, nova = citadas[0], citadas[1]
        grupo = [r for r in registros if r["numero"] == antiga["numero"]
                 and r["ano"] == antiga["ano"] and not r["anexo"]]
        ja_existe = any(r["numero"] == nova["numero"] and r["ano"] == nova["ano"]
                        for r in registros)
        if len(grupo) > 1 and not ja_existe:
            grupo[0]["numero"] = nova["numero"]
            grupo[0]["ano"] = nova["ano"]
            grupo[0]["erratas"].append({"url": e["url"],
                                        "data_publicacao": e.get("data_publicacao"),
                                        "trecho": e["errata"].get("trecho")})
    leis, conflitos = [], []
    grupos = collections.defaultdict(list)
    for r in registros:
        grupos[(r["numero"], r["ano"])].append(r)
    for (numero, ano), grupo in sorted(grupos.items()):
        principais = [r for r in grupo if not r["anexo"]] or grupo
        principal = max(principais, key=lambda r: (bool(r["ementa"]),
                                                   bool(r["data_sancao"])))
        # mantém a publicação mais antiga entre as completas
        completas = [r for r in principais if r["ementa"]]
        if completas:
            principal = completas[0]
        for r in grupo:
            if r is principal:
                continue
            if r["anexo"]:
                principal["anexos"].append({"titulo": r["titulo_publicacao"],
                                            "url": r["url"],
                                            "data_publicacao": r["data_publicacao"]})
            elif (not r["ementa"] or not principal["ementa"]
                  or diario_vinculo._similaridade(r["ementa"], principal["ementa"]) >= 0.8):
                principal["republicacoes"].append(
                    {"url": r["url"], "data_publicacao": r["data_publicacao"],
                     "edicao": r["edicao"]})
            else:
                conflitos.append({"lei": f"{numero}/{ano}",
                                  "publicacoes": [principal["publicacao_id"],
                                                  r["publicacao_id"]],
                                  "motivo": "mesmo número/ano com ementas diferentes"})
                principal["republicacoes"].append(
                    {"url": r["url"], "data_publicacao": r["data_publicacao"],
                     "edicao": r["edicao"]})
        principal.pop("anexo", None)
        leis.append(principal)
    # erratas restantes ligadas à lei citada
    por_chave = {(l["numero"], l["ano"]): l for l in leis}
    erratas_aplicadas = 0
    for e in erratas:
        for citada in e["errata"].get("leis_citadas", []):
            lei = por_chave.get((citada["numero"], citada["ano"]))
            if lei and not any(x["url"] == e["url"] for x in lei["erratas"]):
                lei["erratas"].append({"url": e["url"],
                                       "data_publicacao": e.get("data_publicacao"),
                                       "trecho": e["errata"].get("trecho")})
                erratas_aplicadas += 1
    lacunas = {}
    for ano in sorted({l["ano"] for l in leis}):
        nums = {l["numero"] for l in leis if l["ano"] == ano}
        if nums:
            lacunas[str(ano)] = [n for n in range(min(nums), max(nums) + 1)
                                 if n not in nums]
    leis.sort(key=lambda l: (l["ano"], l["numero"]))
    return leis, erratas, conflitos, lacunas, diario


def montar_materias(materias, tipos, autores_todos, autor_para_parl, nome_de,
                    sessoes, meta_coleta):
    """site/materias.json (índice) + materias-detalhe-<ano>.json."""
    hoje = meta_coleta["coletado_em"][:10]
    autor_info = {a["id"]: a for a in autores_todos}
    sigla_de = {tid: t.get("sigla", "?") for tid, t in tipos.items()}
    tram_por = collections.defaultdict(list)
    status_nome = {x["id"]: (x.get("descricao") or x.get("__str__") or "").strip()
                   for x in _load_opt("status-tramitacao.json", [])}
    unidade_nome = {x["id"]: (x.get("nome") or x.get("__str__") or "").strip()
                    for x in _load_opt("unidades-tramitacao.json", [])}
    for t in _load_opt("tramitacoes.json", []):
        tram_por[t["materia"]].append(t)
    for lst in tram_por.values():
        lst.sort(key=lambda t: (t.get("data_tramitacao") or "", t["id"]))
    docs_por = collections.defaultdict(list)
    tipo_doc = {x["id"]: (x.get("descricao") or x.get("__str__") or "").strip()
                for x in _load_opt("tipos-documento.json", [])}
    for d in _load_opt("documentos-acessorios.json", []):
        docs_por[d["materia"]].append(d)
    for lst in docs_por.values():
        lst.sort(key=lambda d: (d.get("data") or "", d["id"]))
    # itens de pauta por matéria (sessão, resultado, placar, votos)
    sessao_por_id = {x["id"]: x for x in sessoes}
    registros = collections.defaultdict(list)
    for r in _load_opt("registros-votacao.json", []):
        if r.get("ordem"): registros[("ordem", r["ordem"])].append(r)
        if r.get("expediente"): registros[("expediente", r["expediente"])].append(r)
    resultado_nome = {t["id"]: t.get("nome") or t.get("__str__")
                      for t in _load_opt("tipos-resultado-votacao.json", [])}
    votos_item = collections.defaultdict(lambda: collections.defaultdict(list))
    for v in _load_opt("votos.json", []):
        chave = ("ordem", v["ordem"]) if v.get("ordem") else \
            (("expediente", v["expediente"]) if v.get("expediente") else None)
        if chave and v["parlamentar"] in nome_de:
            votos_item[chave][v["voto"]].append(nome_de[v["parlamentar"]])
    pauta_por = collections.defaultdict(list)
    for fonte, arq in (("ordem", "ordem-dia.json"), ("expediente", "expediente-materia.json")):
        for it in _load_opt(arq, []):
            ses = sessao_por_id.get(it.get("sessao_plenaria"))
            if not ses or not it.get("materia"):
                continue
            regs = sorted(registros.get((fonte, it["id"]), []),
                          key=lambda r: r.get("data_hora") or "")
            reg = regs[-1] if regs else None
            pauta_por[it["materia"]].append({
                "sessao_id": ses["id"], "sessao_titulo": ses["__str__"],
                "data": ses["data_inicio"], "numero_ordem": it.get("numero_ordem"),
                "observacao": (it.get("observacao") or "").strip(),
                "resultado": (resultado_nome.get(reg.get("tipo_resultado_votacao")) if reg else None)
                             or (it.get("resultado") or "").strip() or None,
                "placar": ({"sim": reg.get("numero_votos_sim"), "nao": reg.get("numero_votos_nao"),
                            "abstencoes": reg.get("numero_abstencoes")} if reg else None),
                "votos": {k: sorted(v) for k, v in votos_item.get((fonte, it["id"]), {}).items()},
            })
    for lst in pauta_por.values():
        lst.sort(key=lambda x: x["data"])
    # pareceres-matéria ligados por referência na ementa (vínculo inferido)
    por_ref = collections.defaultdict(list)
    for m in materias:
        por_ref[(sigla_de.get(m["tipo"]), m["numero"], m["ano"])].append(m["id"])
    pareceres_ligados = collections.defaultdict(list)
    pareceres_sem_vinculo = 0
    for m in materias:
        if sigla_de.get(m["tipo"]) not in ("PC", "PJ") and m["tipo"] not in (27, 23):
            continue
        achou = None
        for ref in REF_RE.finditer(norm(m.get("ementa"))):
            siglas = REF_TIPOS.get(ref.group(1), [])
            cands = [i for sg in siglas
                     for i in por_ref.get((sg, int(ref.group(2)), int(ref.group(3))), [])
                     if i != m["id"]]
            if len(cands) == 1:
                achou = cands[0]; break
        if achou:
            pareceres_ligados[achou].append(m["id"])
        else:
            pareceres_sem_vinculo += 1
    materia_por_id = {m["id"]: m for m in materias}
    # --- Diário Oficial: leis publicadas, vínculo com projeto aprovado,
    # audiências convocadas e aprovados aguardando publicação.
    leis_diario, erratas_diario, conflitos_diario, lacunas_diario, diario_bruto = _leis_diario()
    candidatos = []
    for m in materias:
        sigla = sigla_de.get(m["tipo"])
        if sigla not in ("PLO", "PLC"):
            continue
        resultados = [x for x in pauta_por.get(m["id"], []) if x["resultado"]]
        if resultados and norm(resultados[-1]["resultado"]).startswith("aprovad"):
            candidatos.append({"id": m["id"], "sigla": sigla, "ano": m["ano"],
                               "numero": m["numero"], "ementa": m.get("ementa") or "",
                               "data_aprovacao": resultados[-1]["data"]})
    vinculos, conflitos_vinculo = diario_vinculo.vincular(leis_diario, candidatos)
    lei_por_materia = {}
    for lei in leis_diario:
        v = vinculos.get((lei["numero"], lei["ano"]))
        lei["vinculo"] = v
        if v:
            lei_por_materia[v["materia_id"]] = {**lei, "nivel": v["nivel"],
                                               "escore": v["escore"]}
    audiencias_diario = _audiencias_diario(materias, tipos)
    audiencias_por_materia = collections.defaultdict(list)
    for a in audiencias_diario:
        if a["materia_id"]:
            audiencias_por_materia[a["materia_id"]].append(a)
    aguardando_pub = []
    for cand in candidatos:
        if cand["id"] in lei_por_materia:
            continue
        m = materia_por_id[cand["id"]]
        aguardando_pub.append({
            "materia_id": cand["id"], "titulo": m["__str__"],
            "tipo_sigla": cand["sigla"], "numero": cand["numero"],
            "ano": cand["ano"], "ementa": (m.get("ementa") or "").strip(),
            "data_aprovacao": cand["data_aprovacao"],
            "dias_desde_aprovacao": _dias(cand["data_aprovacao"], hoje),
            "url": f"{SAPL}/materia/{cand['id']}",
        })
    aguardando_pub.sort(key=lambda x: x["data_aprovacao"] or "")
    indice, detalhe = [], {2025: {}, 2026: {}}
    cont = collections.Counter()
    for m in sorted(materias, key=lambda x: (x.get("data_apresentacao") or "", x["id"]), reverse=True):
        sigla = sigla_de.get(m["tipo"], "?")
        autores = []
        for aid in m.get("autores", []):
            info = autor_info.get(aid, {})
            autores.append({"nome": (info.get("nome") or "").strip(),
                            "categoria": CATEGORIA_AUTOR.get(info.get("tipo"), "outros"),
                            "parlamentar_id": autor_para_parl.get(aid)})
        categorias = sorted({a["categoria"] for a in autores})
        tram = tram_por.get(m["id"], [])
        ultima = tram[-1] if tram else None
        pauta = pauta_por.get(m["id"], [])
        ultimo_voto = next((x for x in reversed(pauta) if x["resultado"]), None)
        if ultima:
            situacao = status_nome.get(ultima["status"], f"Status {ultima['status']} (código do SAPL)")
            situacao_fonte = "tramitacao"
            desde = ultima.get("data_tramitacao")
        elif ultimo_voto:
            situacao = f"Última votação registrada: {ultimo_voto['resultado']}"
            situacao_fonte = "votacao"
            desde = ultimo_voto["data"]
        else:
            situacao = "Sem tramitação registrada no SAPL"
            situacao_fonte = "sem_registro"
            desde = m.get("data_apresentacao")
        aguardando = bool(ultima and ultima["status"] == 54
                          and ultima.get("unidade_tramitacao_destino") in UNIDADES_EXECUTIVO
                          and sigla == "REQ")
        if aguardando: cont["aguardando_executivo"] += 1
        if "executivo" in categorias: cont["executivo"] += 1
        if not any(a["parlamentar_id"] for a in autores): cont["sem_vereador_autor"] += 1
        if m.get("texto_original"): cont["texto_original"] += 1
        entrada = {
            "id": m["id"], "titulo": m["__str__"], "tipo_sigla": sigla,
            "tipo": tipos.get(m["tipo"], {}).get("descricao", sigla),
            "ano": m["ano"], "numero": m["numero"], "data": m.get("data_apresentacao"),
            "ementa": (m.get("ementa") or "").strip(),
            "autores": autores, "categorias": categorias,
            "grupo": classificar(sigla, m.get("ementa")),
            "situacao": situacao, "situacao_fonte": situacao_fonte,
            "situacao_desde": desde, "dias_parado": _dias(desde, hoje),
            "aguardando_executivo": aguardando,
            "destino": unidade_nome.get(ultima.get("unidade_tramitacao_destino")) if ultima else None,
            "texto_original": (m.get("texto_original") or "").replace("http://", "https://", 1) or None,
            "url": f"{SAPL}/materia/{m['id']}",
            "n_tramitacoes": len(tram), "n_documentos": len(docs_por.get(m["id"], [])),
            "n_pareceres": len(pareceres_ligados.get(m["id"], [])) +
                sum(1 for d in docs_por.get(m["id"], []) if d["tipo"] in (1, 17, 18)),
            "n_pautas": len(pauta),
            "lei_resultante": (
                {k: lei_por_materia[m["id"]].get(k) for k in
                 ("numero", "ano", "tipo", "data_sancao", "formula",
                  "data_publicacao", "edicao", "url", "nivel", "escore")}
                if m["id"] in lei_por_materia else None),
            "aguardando_publicacao": m["id"] in {a["materia_id"] for a in aguardando_pub},
        }
        indice.append(entrada)
        detalhe.setdefault(m["ano"], {})[str(m["id"])] = {
            "tramitacao": [{"data": t.get("data_tramitacao"),
                            "status": status_nome.get(t["status"], f"Status {t['status']}"),
                            "texto": (t.get("texto") or "").strip(),
                            "origem": unidade_nome.get(t.get("unidade_tramitacao_local")),
                            "destino": unidade_nome.get(t.get("unidade_tramitacao_destino"))}
                           for t in tram],
            "documentos": [{"nome": (d.get("nome") or "").strip(),
                            "tipo": tipo_doc.get(d["tipo"], f"Tipo {d['tipo']}"),
                            "parecer": d["tipo"] in (1, 17, 18),
                            "data": d.get("data"), "autor": (d.get("autor") or "").strip(),
                            "arquivo": (d.get("arquivo") or "").replace("http://", "https://", 1) or None}
                           for d in docs_por.get(m["id"], [])],
            "pareceres_materias": [
                {"id": pid, "titulo": materia_por_id[pid]["__str__"],
                 "data": materia_por_id[pid].get("data_apresentacao"),
                 "ementa": (materia_por_id[pid].get("ementa") or "").strip(),
                 "autores": [(autor_info.get(a, {}).get("nome") or "").strip()
                             for a in materia_por_id[pid].get("autores", [])],
                 "texto_original": (materia_por_id[pid].get("texto_original") or "")
                    .replace("http://", "https://", 1) or None,
                 "url": f"{SAPL}/materia/{pid}", "vinculo": "inferido_pela_ementa"}
                for pid in pareceres_ligados.get(m["id"], [])],
            "pautas": pauta,
            "lei_resultante": lei_por_materia.get(m["id"]),
            "audiencias": audiencias_por_materia.get(m["id"], []),
        }
    meta = {"coletado_em": meta_coleta["coletado_em"], "conferido_em": hoje,
            "total_materias": len(indice),
            "sem_vereador_autor": cont["sem_vereador_autor"],
            "executivo": cont["executivo"],
            "tramitacoes": sum(len(v) for v in tram_por.values()),
            "documentos_acessorios": sum(len(v) for v in docs_por.values()),
            "texto_original": cont["texto_original"],
            "aguardando_executivo": cont["aguardando_executivo"],
            "pareceres_ligados": sum(len(v) for v in pareceres_ligados.values()),
            "pareceres_sem_vinculo": pareceres_sem_vinculo,
            "por_categoria": dict(collections.Counter(
                c for e in indice for c in e["categorias"])),
            "por_situacao_fonte": dict(collections.Counter(
                e["situacao_fonte"] for e in indice)),
            "leis_publicadas": len(leis_diario),
            "vinculos_confirmados": sum(1 for v in vinculos.values()
                                        if v["nivel"] == "confirmado"),
            "vinculos_provaveis": sum(1 for v in vinculos.values()
                                      if v["nivel"] == "provavel"),
            "leis_sem_vinculo": len(leis_diario) - len(vinculos),
            "aguardando_publicacao": len(aguardando_pub),
            "audiencias_diario": len(audiencias_diario)}
    with open(os.path.join(SITE, "materias.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "materias": indice}, f, ensure_ascii=False)
    for ano, mapa in detalhe.items():
        with open(os.path.join(SITE, f"materias-detalhe-{ano}.json"), "w", encoding="utf-8") as f:
            json.dump({"meta": {"ano": ano, "coletado_em": meta_coleta["coletado_em"]},
                       "detalhe": mapa}, f, ensure_ascii=False)
    diario_meta = {
        "coletado_em": diario_bruto.get("meta", {}).get("coletado_em"),
        "conferido_em": hoje,
        "status_coleta": diario_bruto.get("meta", {}).get("status", "sem_dados"),
        "marca_dagua": diario_bruto.get("meta", {}).get("marca_dagua"),
        "leis": len(leis_diario),
        "leis_por_ano": dict(collections.Counter(str(l["ano"]) for l in leis_diario)),
        "vinculos_confirmados": meta["vinculos_confirmados"],
        "vinculos_provaveis": meta["vinculos_provaveis"],
        "leis_sem_vinculo": meta["leis_sem_vinculo"],
        "aguardando_publicacao": len(aguardando_pub),
        "audiencias": len(audiencias_diario),
        "audiencias_futuras": sum(1 for a in audiencias_diario
                                  if (a["data_evento"] or "") >= hoje),
        "erratas": len(erratas_diario),
        "conflitos": conflitos_diario + conflitos_vinculo,
        "lacunas_numeracao": lacunas_diario,
        "fonte": "https://diario.parademinas.mg.gov.br",
    }
    with open(os.path.join(SITE, "diario.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": diario_meta, "leis": leis_diario,
                   "audiencias": audiencias_diario,
                   "aguardando_publicacao": aguardando_pub,
                   "publicacoes": diario_bruto.get("publicacoes", [])},
                  f, ensure_ascii=False)
    print("diario.json:", json.dumps(diario_meta, ensure_ascii=False)[:600])
    print("materias.json:", json.dumps(meta, ensure_ascii=False))
    return meta

def montar_sapl(sessoes, meta_coleta):
    """site/sapl.json: contadores dos módulos vazios/parados para a
    seção de comentário. Só números e datas; o texto fica no front."""
    hoje = meta_coleta["coletado_em"][:10]
    modulos = _load_opt("modulos-sapl.json", {})
    sessao_data = {s["id"]: s["data_inicio"] for s in sessoes}
    def item(chave):
        d = modulos.get(chave, {})
        ultimo = d.get("ultimo_registro")
        return {"total": d.get("total"), "ultimo_registro": ultimo,
                "dias_desde": _dias(ultimo, hoje) if ultimo else None}
    oradores = item("oradores_expediente"); oradores_od = item("oradores_ordem_dia")
    datas_oradores = [sessao_data.get(r.get("sessao_plenaria"))
                      for chave in ("oradores_expediente", "oradores_ordem_dia")
                      for r in modulos.get(chave, {}).get("registros", [])]
    datas_oradores = [d for d in datas_oradores if d]
    # sessões históricas dos oradores podem não estar na legislatura atual;
    # nesse caso a data conhecida da conferência é mantida como referência
    ultimo_orador = max(datas_oradores) if datas_oradores else "2022-04-18"
    sem_ata = [s for s in sessoes if not s.get("upload_ata")]
    sem_ata.sort(key=lambda s: s["data_inicio"])
    dados = {
        "meta": {"coletado_em": meta_coleta["coletado_em"], "conferido_em": hoje},
        "audiencias": item("audiencias"),
        "normas_desde_2025": item("normas_desde_2025"),
        "leis_ordinarias_desde_2022": item("leis_ordinarias_desde_2022"),
        "leis_complementares_desde_2022": item("leis_complementares_desde_2022"),
        "oradores": {"total": (oradores["total"] or 0) + (oradores_od["total"] or 0),
                     "ultimo_registro": ultimo_orador,
                     "dias_desde": _dias(ultimo_orador, hoje)},
        "frentes": item("frentes"),
        "correspondencias": item("correspondencias"),
        "ocorrencias": item("ocorrencias"),
        "consideracoes_finais": item("consideracoes_finais"),
        "retiradas_pauta": item("retiradas_pauta"),
        "parecer_estruturado": item("parecer_estruturado"),
        "relatoria_estruturada": item("relatoria_estruturada"),
        "expediente_materias_legislatura": len(_load_opt("expediente-materia.json", [])),
        "expediente_textos_legislatura": len(_load_opt("expediente-sessao.json", [])),
        "sessoes_sem_ata": [{"id": s["id"], "titulo": s["__str__"], "data": s["data_inicio"],
                             "dias_desde": _dias(s["data_inicio"], hoje)} for s in sem_ata],
        "total_sessoes": len(sessoes),
        "sessoes_com_ata": sum(1 for s in sessoes if s.get("upload_ata")),
    }
    with open(os.path.join(SITE, "sapl.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    print("sapl.json:", json.dumps(dados, ensure_ascii=False)[:400])
    return dados["meta"]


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
        niveis = {n["id"]: (n.get("descricao") or n.get("__str__") or "").strip()
                   for n in _load_opt("niveis-instrucao.json", [])}
        historico_filiacoes = sorted(
            ({"partido": partidos.get(f["partido"], "?"), "desde": f.get("data"),
              "ate": f.get("data_desfiliacao")}
             for f in filiacoes if f["parlamentar"] == pid),
            key=lambda f: f["desde"] or "")
        bio = re.sub(r"<[^>]+>", " ", parl.get("biografia") or "")
        bio = re.sub(r"\s+", " ", html_mod.unescape(bio)).strip()
        vereadores.append({
            "perfil": {
                "foto": (parl.get("fotografia") or "").replace("http://", "https://", 1) or None,
                "gabinete": parl.get("numero_gab_parlamentar"),
                "profissao": (parl.get("profissao") or "").strip() or None,
                "escolaridade": niveis.get(parl.get("nivel_instrucao")),
                "locais_atuacao": (parl.get("locais_atuacao") or "").strip() or None,
                "biografia": bio or None,
                "votos_recebidos": mand.get("votos_recebidos"),
                "filiacoes": historico_filiacoes,
            },
            "id": pid, "nome": parl["nome_parlamentar"],
            "nome_completo": parl.get("nome_completo") or parl["nome_parlamentar"],
            "partido": partido_de.get(pid, "?"),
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
<li><strong>Fontes oficiais:</strong> API pública do SAPL da Câmara e Diário Oficial Eletrônico do Município. Cada número tem link para a fonte.</li>
<li><strong>Atualização:</strong> as fontes oficiais são verificadas diariamente e o site é atualizado quando há mudança relevante (sessão, votação, lei publicada, audiência convocada, veto ou resposta do Executivo). Mudança miúda de tramitação ou matéria de rotina entra na atualização seguinte.</li>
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
<li><strong>Sessões — pauta ≠ ata:</strong> a pauta é o que estava previsto (itens da Ordem do Dia e do
expediente no SAPL); a ata é o registro oficial do que aconteceu, publicada depois e às vezes com atraso.
Item pautado não é item votado: item sem registro de votação aparece como “sem votação registrada”.</li>
<li><strong>Resultados e placares (dado oficial):</strong> resultado, tipo de votação e placar vêm do registro
de votação do SAPL. Votação em bloco ou simbólica pode aprovar vários itens sem voto individual de cada
vereador; quando há voto nominal, ele aparece item a item.</li>
<li><strong>Presença na sessão ≠ presença na Ordem do Dia:</strong> são duas listas oficiais diferentes e as
duas são mostradas. Ausência “sem justificativa localizada” significa apenas que nenhuma justificativa foi
encontrada nos dados consultados.</li>
<li><strong>Discussões e falas (trechos da ata oficial):</strong> a ata resume as discussões e as falas da
tribuna — não é transcrição literal da reunião. O Radar recorta os trechos pelos títulos da própria ata,
sem reescrever; trechos longos podem ser cortados com “[&hellip;]” e o texto completo está no link da ata.
Vídeo é link para a gravação oficial; nenhuma transcrição do vídeo é apresentada como oficial.</li>
<li><strong>Contas do Radar:</strong> totais por sessão (itens, aprovados, rejeitados, presentes) são somas
nossas sobre os dados oficiais, sempre com link para conferir na fonte.</li>
<li><strong>Agenda da Câmara:</strong> próximas sessões e reuniões de comissões são apenas as já cadastradas
no SAPL na data da última verificação. Sessão futura pode ainda não estar cadastrada; ausência na lista não prova que
não haverá reunião. A Agenda de Eventos do site oficial da Câmara não tem fonte estruturada (API/RSS) e é
apenas ligada, não coletada. Audiências públicas vêm das convocações do Diário Oficial,
porque o módulo de audiências do SAPL está parado em 2018.</li>
<li><strong>Comissões:</strong> membros, cargos e reuniões vêm do SAPL. Presença em reunião de comissão não
é campo estruturado (só consta na ata da reunião); por isso o Radar mostra a reunião cadastrada da comissão
sem afirmar que o vereador esteve presente.</li>
<li><strong>Atividade registrada (não é agenda individual):</strong> a linha do tempo de cada vereador junta
presença em sessões, votos nominais agrupados por sessão, propostas protocoladas, participação em comissões
e falas registradas nas atas extraídas. Não é a agenda completa do vereador nem medida de cumprimento:
atendimentos no gabinete, visitas e reuniões externas podem não aparecer nas fontes oficiais consultadas.</li>
<li><strong>Matérias da Câmara:</strong> todas as matérias de 2025 e 2026, de qualquer autor —
vereadores, Executivo Municipal, comissões, Mesa, Procuradoria e órgãos. Projetos do Executivo ficam
separados da produção individual dos vereadores. Andamento, pauta e votações entram no site
quando a verificação diária encontra mudança relevante no SAPL; o Radar não prevê decisão futura
nem data de votação não publicada.</li>
<li><strong>Situação e tramitação:</strong> o campo de resultado da matéria vem vazio do SAPL, então a
situação mostrada é derivada, nesta ordem: último registro de tramitação; se não houver, última votação
registrada em sessão; se não houver nenhum dos dois, “sem tramitação registrada no SAPL”. A tramitação
desde 2025 é esparsa: na maioria dos projetos não há registro de andamento, só o ato final dos
requerimentos. “Dias parado” conta desde o último registro localizado — andamento não lançado no SAPL
não aparece.</li>
<li><strong>Aguardando resposta do Executivo (conta nossa, inferência):</strong> o status oficial
“aguardando resposta” não é usado desde 2025. O Radar marca requerimento aprovado e encaminhado a
órgão do Executivo, sem registro posterior no SAPL. Isso não prova que a Prefeitura não respondeu:
resposta fora do sistema, ou não lançada, não aparece. O tempo mostrado mede desde o encaminhamento
registrado.</li>
<li><strong>Pareceres:</strong> pareceres em documento acessório já vêm ligados à matéria pelo SAPL.
Pareceres cadastrados como matéria própria são ligados pela referência na ementa
(ex.: “Parecer ao Projeto de Lei nº 04/2025”) apenas quando a referência aponta para uma única matéria;
esse vínculo é marcado como inferido. Sem referência única, o parecer aparece na lista de matérias sem
ligação forçada.</li>
<li><strong>Texto integral e documentos acessórios:</strong> links para os PDFs oficiais do SAPL, quando
publicados. Matéria sem PDF aparece sem link; o Radar não reproduz o texto.</li>
<li><strong>Perfil do vereador:</strong> foto, gabinete, profissão, escolaridade, locais de atuação,
biografia, votos recebidos na eleição e filiações partidárias vêm do cadastro oficial do SAPL e podem
estar desatualizados na fonte. Nenhum telefone ou e-mail pessoal é publicado.</li>
<li><strong>Bancadas, bloco e comissões:</strong> bancadas e bloco vêm do SAPL; lideranças constam só
como texto livre na descrição, datado, e são exibidas como tal. Finalidade, local e periodicidade das
comissões são o texto cadastrado; campo vazio é mostrado como não informado.</li>
<li><strong>“O SAPL por dentro” (comentário do Radar):</strong> seção separada de opinião sobre a
atualização dos módulos do SAPL. Os números e datas são contados na verificação das fontes oficiais; o comentário é
nosso, sobre o fato, sem alvo pessoal. Módulo vazio pode significar cadastro não alimentado ou fato que
não existe (ex.: nenhuma frente parlamentar criada) — o texto distingue os casos. Nenhum número das
fichas depende dessa seção.</li>
<li><strong>Leis publicadas (Diário Oficial):</strong> número, ementa, sanção ou promulgação, edição e
link vêm do Diário Oficial do Município, conferido na verificação diária nas categorias de lei, erratas de lei e
convocações de audiência pública. Republicação e anexo não viram lei nova; errata que renumera corrige
o registro. Leis de títulos honoríficos podem sair em “extrato de leis”, várias num ato só, sem texto
individual localizado.</li>
<li><strong>Vínculo lei ↔ projeto (conta nossa, inferência):</strong> a lei publicada não cita o projeto
de origem. O Radar cruza ementa, tipo (ordinária/complementar), ano e cronologia com os projetos
aprovados no SAPL e declara o nível: confirmado (ementa idêntica ou quase, candidato único), provável
(semelhança alta com ementa genérica ou concorrência — não é fato) ou sem vínculo seguro. Atribuição é
um-para-um; conflito fica registrado e não força ligação.</li>
<li><strong>Aprovado aguardando publicação:</strong> projeto de lei aprovado em sessão e sem lei
localizada no Diário até a última verificação. Ausência no Diário não prova veto nem arquivamento: sanção,
veto, promulgação ou publicação podem estar em curso, fora do recorte consultado ou em ato não localizado.
O tempo mostrado conta desde a última aprovação registrada em sessão.</li>
<li><strong>Audiências públicas (Diário Oficial):</strong> data, hora, local, tema e projeto citado vêm
da convocação publicada; errata de horário é aplicada e mostrada. Convocação não prova que a audiência
aconteceu nem quem participou.</li>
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
    meta_sessoes = montar_sessoes(
        sessoes, _load_opt("tipos-sessao.json", []), materias,
        _load_opt("autores.json", []), nome_de, [m["parlamentar"] for m in mandatos],
        presencas, pres_od, justs, votos, meta_coleta)
    data["meta"]["sessoes_detalhe"] = meta_sessoes
    data["meta"]["materias"] = montar_materias(
        materias, tipos, _load_opt("autores.json", []), autor_para_parl,
        nome_de, sessoes, meta_coleta)
    data["meta"]["agenda"] = montar_agenda(sessoes, nome_de, meta_coleta,
                                           materias, tipos)
    data["meta"]["sapl"] = montar_sapl(sessoes, meta_coleta)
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
