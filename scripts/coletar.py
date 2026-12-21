#!/usr/bin/env python3
"""Coleta educada da API pública do SAPL de Pará de Minas-MG.
Uso local / futuro robô diário. Não publica nada.
Remove contatos pessoais e metadados de assinatura antes de salvar.
"""
import http.client, json, shutil, subprocess, time, urllib.request, urllib.parse, os, datetime, sys

BASE = "https://sapl.parademinas.mg.leg.br/api"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "dados")
os.makedirs(OUT, exist_ok=True)
UA = "RadarParaDeMinas/0.1 (projeto cidadao; dados publicos SAPL; coleta moderada)"
DELAY = 0.35
req_count = 0

def clean(obj):
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()
                if k not in ("metadata", "telefone", "telefone_celular", "email", "operadores",
                             "telefone_reuniao", "telefone_secretaria", "fax_secretaria",
                             "secretario", "endereco_secretaria")}
    if isinstance(obj, list):
        return [clean(x) for x in obj]
    return obj

def _ler_corpo(r):
    """Lê o corpo em blocos. O SAPL responde com Content-Length e fecha a
    conexão; sob instabilidade, fecha antes de entregar todos os bytes e o
    urllib levanta IncompleteRead (visto em 2026-12-19). Nesse caso devolve
    o parcial: quem chama só aceita se o JSON estiver completo."""
    partes = []
    try:
        while True:
            bloco = r.read(65536)
            if not bloco:
                break
            partes.append(bloco)
    except http.client.IncompleteRead as e:
        if e.partial:
            partes.append(e.partial)
    return b"".join(partes)

CURL = shutil.which("curl")

def _baixar(url, accept, timeout=30):
    """Baixa o corpo da resposta. Transporte principal: curl (presente
    aqui e no runner ubuntu do GitHub Actions). Motivo (2026-12-20): o
    SAPL trunca sistematicamente as respostas ao urllib (IncompleteRead
    em ~48-52 KB, nas 5 tentativas), enquanto curl/requests baixam a
    mesma URL íntegra. urllib fica só como fallback sem curl.
    Corpo truncado/erro HTTP levanta exceção e cai no retry de quem
    chama — nunca entra dado pela metade."""
    if CURL:
        proc = subprocess.run(
            [CURL, "--fail", "--silent", "--show-error", "--compressed",
             "--max-time", str(timeout), "-A", UA,
             "-H", f"Accept: {accept}", url],
            capture_output=True, timeout=timeout + 15)
        if proc.returncode != 0:
            raise RuntimeError(
                f"curl saiu {proc.returncode}: "
                f"{proc.stderr.decode('utf-8', 'replace').strip()[:200]}")
        return proc.stdout
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": accept,
        "Accept-Encoding": "identity", "Connection": "close"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return _ler_corpo(r)

def get(path, params=None):
    global req_count
    params = dict(params or {})
    params.setdefault("page_size", 100)
    url = f"{BASE}/{path}?" + urllib.parse.urlencode(params)
    esperas = (30, 60, 120, 240)  # entre as 5 tentativas: janela total ~8min
    for attempt in range(5):
        try:
            corpo = _baixar(url, "application/json", timeout=30)
            # Só aceita JSON completo e no formato da API; corpo truncado
            # falha aqui e cai no retry, nunca entra dado pela metade.
            data = json.loads(corpo.decode("utf-8"))
            if not isinstance(data, dict) or "results" not in data:
                raise ValueError("resposta fora do formato da API")
            req_count += 1
            time.sleep(DELAY)
            return data
        except Exception as e:
            print(f"  retry {attempt+1} {url}: {e}", file=sys.stderr)
            if attempt < len(esperas):
                time.sleep(esperas[attempt])
    raise RuntimeError(f"falhou: {url}")

def get_all(path, params=None):
    params = dict(params or {})
    first = get(path, {**params, "page": 1})
    results = list(first.get("results", []))
    total_pages = first.get("pagination", {}).get("total_pages", 1)
    total = first.get("pagination", {}).get("total_entries", len(results))
    for p in range(2, total_pages + 1):
        d = get(path, {**params, "page": p})
        results.extend(d.get("results", []))
    return clean(results), total

def get_all_in(path, field, ids, chunk=30):
    """Busca por lista de ids com filtro __in, em lotes (URL curta)."""
    out, total = [], 0
    ids = list(ids)
    for i in range(0, len(ids), chunk):
        lst, t = get_all(path, {f"{field}__in": ",".join(str(x) for x in ids[i:i + chunk])})
        out.extend(lst); total += t
    return out, total

def save(name, data):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(name, len(data) if isinstance(data, list) else "")

def main():
    meta = {"coletado_em": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).isoformat(),
            "fonte": BASE, "totais_api": {}}
    mandatos, t = get_all("parlamentares/mandato/", {"legislatura": 43}); save("mandatos.json", mandatos); meta["totais_api"]["mandatos"] = t
    parl_ids = [m["parlamentar"] for m in mandatos]
    parlamentares, t = get_all("parlamentares/parlamentar/"); save("parlamentares.json", [p for p in parlamentares if p["id"] in parl_ids])
    filiacoes, t = get_all("parlamentares/filiacao/"); save("filiacoes.json", [f for f in filiacoes if f["parlamentar"] in parl_ids])
    partidos, t = get_all("parlamentares/partido/"); save("partidos.json", partidos)
    tipos, t = get_all("materia/tipomaterialegislativa/"); save("tipos-materia.json", tipos)
    tipos_sessao, t = get_all("sessao/tiposessaoplenaria/"); save("tipos-sessao.json", tipos_sessao)
    sessoes, t = get_all("sessao/sessaoplenaria/", {"legislatura": 43}); save("sessoes.json", sessoes); meta["totais_api"]["sessoes"] = t

    autores = {}
    for pid in parl_ids:
        lst, _ = get_all("base/autor/", {"object_id": pid})
        match = [a for a in lst if a.get("tipo") == 1]
        if match:
            autores[pid] = match[0]["id"]
    save("mapa-parlamentar-autor.json", {str(k): v for k, v in autores.items()})
    print("autores mapeados", len(autores), "de", len(parl_ids))

    materias = []
    for ano in (2025, 2026):
        lst, t = get_all("materia/materialegislativa/", {"ano": ano})
        meta["totais_api"][f"materias_{ano}"] = t
        materias.extend(lst); print("materias", ano, len(lst), "total api", t)
    save("materias-2025-2026.json", materias)

    autorias, presencas, presencas_od, justificativas, votos = [], [], [], [], []
    # autorias completas nao sao coletadas: a lista de autores ja vem em cada
    # materia; "primeiro autor" fica como limitacao declarada.
    for pid in parl_ids:
        for path, acc, extra in [("sessao/sessaoplenariapresenca/", presencas, {}),
                          ("sessao/presencaordemdia/", presencas_od, {}),
                          ("sessao/justificativaausencia/", justificativas, {}),
                          ("sessao/votoparlamentar/", votos, {"data_hora__gte": "2025-01-01"})]:
            lst, t = get_all(path, {"parlamentar": pid, **extra})
            acc.extend(lst)
        print("parlamentar", pid, "ok; requisicoes ate aqui", req_count)
    save("autorias.json", autorias)
    save("presencas.json", presencas)
    save("presencas-ordem-dia.json", presencas_od)
    save("justificativas.json", justificativas)
    save("votos.json", votos)

    # --- Sessões: pauta (Ordem do Dia/expediente), registros de votação,
    # mesa diretora e nomes de todos os autores (inclui Executivo/comissões).
    # Coleta global paginada filtrada por data; o processamento restringe
    # às sessões da legislatura. Filtros aninhados (ordem__sessao_plenaria)
    # são ignorados pela API, por isso não são usados.
    sessao_ids = [s["id"] for s in sessoes]
    autores_todos, t = get_all("base/autor/"); save("autores.json", autores_todos)
    meta["totais_api"]["autores"] = t
    # Ordem do Dia/expediente: buscar sessão a sessão. A listagem global
    # paginada ordena por numero_ordem (muitos empates) e devolve itens
    # duplicados/omitidos entre páginas — conferido em 2026-12-11:
    # 1.062 linhas, só 999 ids únicos, faltando o item 2 da sessão 365.
    ordem_dia, exp_materia = [], []
    for sid in sessao_ids:
        lst, _ = get_all("sessao/ordemdia/", {"sessao_plenaria": sid})
        ordem_dia.extend(lst)
        lst, _ = get_all("sessao/expedientemateria/", {"sessao_plenaria": sid})
        exp_materia.extend(lst)
    save("ordem-dia.json", ordem_dia); meta["totais_api"]["ordem_dia"] = len(ordem_dia)
    save("expediente-materia.json", exp_materia)
    meta["totais_api"]["expediente_materia"] = len(exp_materia)
    exp_sessao, t = get_all_in("sessao/expedientesessao/", "sessao_plenaria", sessao_ids)
    save("expediente-sessao.json", exp_sessao); meta["totais_api"]["expediente_sessao"] = t
    registros, t = get_all("sessao/registrovotacao/", {"data_hora__gte": "2025-01-01"})
    save("registros-votacao.json", registros); meta["totais_api"]["registros_votacao"] = t
    mesa, t = get_all_in("sessao/integrantemesa/", "sessao_plenaria", sessao_ids)
    save("mesa.json", mesa); meta["totais_api"]["mesa"] = t
    cargos, _ = get_all("parlamentares/cargomesa/"); save("cargos-mesa.json", cargos)
    tipos_resultado, _ = get_all("sessao/tiporesultadovotacao/")
    save("tipos-resultado-votacao.json", tipos_resultado)

    # --- Agenda: comissões, composições, participações e reuniões.
    # Presença em reunião de comissão não é campo estruturado no SAPL
    # (só consta na ata); por isso coletamos a reunião, sem presença.
    comissoes, t = get_all("comissoes/comissao/"); save("comissoes.json", comissoes)
    meta["totais_api"]["comissoes"] = t
    reunioes, t = get_all("comissoes/reuniao/", {"data__gte": "2025-01-01"})
    save("reunioes-comissoes.json", reunioes); meta["totais_api"]["reunioes_comissoes"] = t
    composicoes, _ = get_all("comissoes/composicao/"); save("composicoes.json", composicoes)
    participacoes, t = get_all("comissoes/participacao/",
                               {"data_designacao__gte": "2025-01-01"})
    save("participacoes-comissoes.json", participacoes)
    meta["totais_api"]["participacoes_comissoes"] = t
    cargos_comissao, _ = get_all("comissoes/cargocomissao/")
    save("cargos-comissao.json", cargos_comissao)

    # --- Dados vivos: tramitação, documentos acessórios, bancadas/bloco,
    # perfil e contadores dos módulos vazios/parados (seção de comentário).
    tramitacoes, t = get_all("materia/tramitacao/", {"data_tramitacao__gte": "2025-01-01"})
    save("tramitacoes.json", tramitacoes); meta["totais_api"]["tramitacoes_desde_2025"] = t
    status_tram, _ = get_all("materia/statustramitacao/"); save("status-tramitacao.json", status_tram)
    unidades, _ = get_all("materia/unidadetramitacao/"); save("unidades-tramitacao.json", unidades)
    docs_acess, t = get_all("materia/documentoacessorio/", {"data__gte": "2025-01-01"})
    save("documentos-acessorios.json", docs_acess)
    meta["totais_api"]["documentos_acessorios_desde_2025"] = t
    tipos_doc, _ = get_all("materia/tipodocumento/"); save("tipos-documento.json", tipos_doc)
    tipos_autor, _ = get_all("base/tipoautor/"); save("tipos-autor.json", tipos_autor)
    niveis, _ = get_all("parlamentares/nivelinstrucao/"); save("niveis-instrucao.json", niveis)
    bancadas, t = get_all("sessao/bancada/", {"legislatura": 43})
    save("bancadas.json", bancadas); meta["totais_api"]["bancadas"] = t
    blocos, t = get_all("parlamentares/bloco/"); save("blocos.json", blocos)
    meta["totais_api"]["blocos"] = t
    bloco_membros, _ = get_all("parlamentares/blocomembro/")
    save("bloco-membros.json", bloco_membros)

    # Módulos vazios/parados: contagem e último registro, para a seção
    # "O SAPL por dentro". Falha num módulo não quebra a coleta inteira.
    modulos = {}
    def modulo(nome, path, params=None, campo_data=None):
        try:
            lst, t = get_all(path, params or {})
            datas = sorted(str(x[campo_data])[:10] for x in lst if campo_data and x.get(campo_data))
            modulos[nome] = {"total": t, "ultimo_registro": datas[-1] if datas else None,
                             "registros": lst if t <= 30 else []}
        except Exception as e:
            print(f"modulo {nome}: falhou ({e})", file=sys.stderr)
            modulos[nome] = {"total": None, "ultimo_registro": None, "registros": []}
    modulo("audiencias", "audiencia/audienciapublica/", campo_data="data")
    modulo("normas_desde_2025", "norma/normajuridica/", {"ano__gte": 2025}, "data")
    modulo("leis_ordinarias_desde_2022", "norma/normajuridica/",
           {"tipo": 1, "ano__gte": 2022}, "data")
    modulo("leis_complementares_desde_2022", "norma/normajuridica/",
           {"tipo": 2, "ano__gte": 2022}, "data")
    modulo("oradores", "sessao/orador/")
    # oradores históricos: a data vem da sessão; guardamos os ids de sessão
    modulo("oradores_expediente", "sessao/oradorexpediente/")
    modulo("oradores_ordem_dia", "sessao/oradorordemdia/")
    modulo("frentes", "parlamentares/frenteparlamentar/")
    modulo("correspondencias", "sessao/correspondencia/")
    modulo("ocorrencias", "sessao/ocorrenciasessao/")
    modulo("consideracoes_finais", "sessao/consideracoesfinais/")
    modulo("retiradas_pauta", "sessao/retiradapauta/")
    modulo("parecer_estruturado", "materia/parecer/")
    modulo("relatoria_estruturada", "materia/relatoria/")
    save("modulos-sapl.json", modulos)

    # Diário Oficial (2ª fonte): falha isolada não derruba o SAPL;
    # sem dados novos, o processamento reaproveita o site/diario.json.
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import diario as diario_mod
        dados_diario = diario_mod.coletar()
        save("diario.json", dados_diario)
        meta["diario"] = dados_diario["meta"]
    except Exception as e:
        print(f"Diário Oficial: coleta falhou, segue só com SAPL ({e})",
              file=sys.stderr)
        meta["diario"] = {"status": "falhou", "erro": str(e)[:200]}

    meta["requisicoes"] = req_count
    meta["contagens"] = {"materias": len(materias), "autorias": len(autorias), "presencas": len(presencas),
                         "presencas_ordem_dia": len(presencas_od), "justificativas": len(justificativas),
                         "votos": len(votos), "sessoes": len(sessoes),
                         "ordem_dia": len(ordem_dia), "expediente_materia": len(exp_materia),
                         "expediente_sessao": len(exp_sessao), "registros_votacao": len(registros),
                         "mesa": len(mesa), "autores": len(autores_todos),
                         "comissoes": len(comissoes), "reunioes_comissoes": len(reunioes),
                         "participacoes_comissoes": len(participacoes),
                         "tramitacoes": len(tramitacoes),
                         "documentos_acessorios": len(docs_acess),
                         "bancadas": len(bancadas), "blocos": len(blocos)}
    save("coleta-meta.json", meta)
    print(json.dumps(meta, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
