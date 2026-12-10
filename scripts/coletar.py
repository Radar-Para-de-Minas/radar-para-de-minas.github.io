#!/usr/bin/env python3
"""Coleta educada da API pública do SAPL de Pará de Minas-MG.
Uso local / futuro robô diário. Não publica nada.
Remove contatos pessoais e metadados de assinatura antes de salvar.
"""
import json, time, urllib.request, urllib.parse, os, datetime, sys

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
                if k not in ("metadata", "telefone", "telefone_celular", "email", "operadores")}
    if isinstance(obj, list):
        return [clean(x) for x in obj]
    return obj

def get(path, params=None):
    global req_count
    params = dict(params or {})
    params.setdefault("page_size", 100)
    url = f"{BASE}/{path}?" + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            req_count += 1
            time.sleep(DELAY)
            return data
        except Exception as e:
            print(f"  retry {attempt+1} {url}: {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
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
    meta["requisicoes"] = req_count
    meta["contagens"] = {"materias": len(materias), "autorias": len(autorias), "presencas": len(presencas),
                         "presencas_ordem_dia": len(presencas_od), "justificativas": len(justificativas),
                         "votos": len(votos), "sessoes": len(sessoes)}
    save("coleta-meta.json", meta)
    print(json.dumps(meta, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
