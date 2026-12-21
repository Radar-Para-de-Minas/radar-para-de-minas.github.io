#!/usr/bin/env python3
"""Coleta moderada do Diário Oficial de Pará de Minas (2ª fonte do Radar).

Só categorias aprovadas: Lei, erratas/correções que tratem de lei ou de
audiência pública, e convocações de audiência pública. Não coleta
decretos, portarias, pessoal, contratos, licitações nem notificações, e
não guarda o texto integral nem o nome de quem publicou — só metadados
e link oficial.

Incremental: reaproveita as publicações já conhecidas (cache local ou
site/diario.json publicado) e busca na pesquisa só a janela recente com
sobreposição. Falha aqui é isolada por quem chama: o SAPL segue.
Só biblioteca padrão.
"""
import datetime
import html as html_mod
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

BASE = "https://diario.parademinas.mg.gov.br"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 RadarParaDeMinas/0.1 (projeto cidadao; Diario Oficial; coleta moderada)"
DELAY = 0.25
MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5,
         "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10,
         "novembro": 11, "dezembro": 12}
req_count = 0


def norm(s):
    return unicodedata.normalize("NFD", str(s or "")).encode(
        "ascii", "ignore").decode().lower()


CURL = shutil.which("curl")


def _baixar(url, timeout=60):
    """Transporte principal: curl (aqui e no runner ubuntu do Actions).
    O servidor da Câmara trunca respostas ao urllib de forma sistemática
    (visto no SAPL em 2026-12-20); curl baixa íntegro. urllib é só
    fallback sem curl, mantendo a checagem de Content-Length para HTML
    truncado não perder dado em silêncio. Erro/truncamento levanta
    exceção e cai no retry de quem chama."""
    if CURL:
        proc = subprocess.run(
            [CURL, "--fail", "--silent", "--show-error", "--compressed",
             "--max-time", str(timeout), "-A", UA,
             "-H", "Accept: text/html", url],
            capture_output=True, timeout=timeout + 15)
        if proc.returncode != 0:
            raise RuntimeError(
                f"curl saiu {proc.returncode}: "
                f"{proc.stderr.decode('utf-8', 'replace').strip()[:200]}")
        return proc.stdout
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html",
        "Accept-Encoding": "identity", "Connection": "close"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        esperado = r.headers.get("Content-Length")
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
        bruto = b"".join(partes)
    if esperado is not None and len(bruto) < int(esperado):
        raise http.client.IncompleteRead(bruto, int(esperado))
    return bruto


def _fetch(url):
    global req_count
    ultimo = None
    for tentativa in range(3):
        try:
            corpo = _baixar(url, timeout=60).decode("utf-8", "replace")
            req_count += 1
            time.sleep(DELAY)
            return corpo
        except Exception as e:  # rede lenta do Diário: tenta de novo
            ultimo = e
            time.sleep(2 * (tentativa + 1))
    raise RuntimeError(f"Diário não respondeu: {url} ({ultimo})")


def _texto(html_bruto):
    s = re.sub(r"<style.*?</style>", " ", html_bruto, flags=re.S | re.I)
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"</(p|div|tr|li|h\d)>", "\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = html_mod.unescape(re.sub(r"<[^>]+>", " ", s))
    linhas = [" ".join(x.split()) for x in s.splitlines()]
    return [x for x in linhas if x]


def _data_br(s):
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", s or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None


def _data_extenso(s):
    m = re.search(r"(\d{1,2})\s+de\s+([a-zç]+)\s+de\s+(20\d\d)", norm(s))
    if not m or m.group(2) not in MESES:
        return None
    return f"{m.group(3)}-{MESES[m.group(2)]:02d}-{int(m.group(1)):02d}"


def pesquisar(params, max_paginas=20):
    """Linhas da pesquisa: id, título, órgão, categoria, data."""
    linhas, vistos = [], set()
    for pagina in range(1, max_paginas + 1):
        q = dict(params, page=pagina)
        html_bruto = _fetch(f"{BASE}/pesquisa?" + urllib.parse.urlencode(q))
        achou = 0
        for tr in re.findall(r"<tr>(.*?)</tr>", html_bruto, re.S):
            celulas = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            m = re.search(r'href="https://diario\.parademinas\.mg\.gov\.br/(\d+)"', tr)
            if len(celulas) < 3 or not m:
                continue
            divs = re.findall(r"<div[^>]*>(.*?)</div>", celulas[0], re.S)
            textos = [" ".join(html_mod.unescape(re.sub(r"<[^>]+>", " ", d)).split())
                      for d in divs]
            categoria = " ".join(html_mod.unescape(
                re.sub(r"<[^>]+>", " ", celulas[1])).split())
            data = " ".join(html_mod.unescape(
                re.sub(r"<[^>]+>", " ", celulas[2])).split())
            pid = int(m.group(1))
            achou += 1
            if pid in vistos:
                continue
            vistos.add(pid)
            linhas.append({
                "id": pid,
                "titulo": textos[0] if textos else "",
                "orgao": textos[1] if len(textos) > 1 else "",
                "categoria": categoria,
                "data_publicacao": _data_br(data),
                "url": f"{BASE}/{pid}",
            })
        if achou < 50:
            break
    return linhas


LEI_RE = re.compile(
    r"lei\s+(complementar\s+)?n?[ºo°.]?\s*([\d.\s]+?)\s*/\s*(20\d\d|\d\d)\b", re.I)
PARSER_VERSAO = 3


def _numero_lei(titulo):
    m = LEI_RE.search(norm(titulo).replace("º", "o"))
    if not m:
        return None
    numero = int(re.sub(r"\D", "", m.group(2)))
    ano = int(m.group(3))
    if ano < 100:
        ano += 2000
    if not (1000 <= numero <= 99999):
        return None
    return {"tipo": "complementar" if m.group(1) else "ordinaria",
            "numero": numero, "ano": ano}


def _parse_publicacao(linha, html_bruto):
    linhas = _texto(html_bruto)
    texto = "\n".join(linhas)
    pub = dict(linha)
    m = re.search(r"(\d{1,2} de [a-zç]+ de 20\d\d)\s*\|\s*Edição Nº\s*(\d+)",
                  texto, re.I)
    if m:
        pub["data_publicacao"] = _data_extenso(m.group(1)) or pub["data_publicacao"]
        pub["edicao"] = int(m.group(2))
    # corpo: entre o título repetido e o rodapé "Publicado por"
    corpo = linhas[:]
    for i, x in enumerate(linhas):
        if x.startswith("Publicado por"):
            corpo = linhas[:i]
            break
    pub["_corpo"] = corpo
    return pub


def _extrair_lei(pub):
    info = _numero_lei(pub["titulo"])
    if not info:
        # título pode vir sem número; tenta no corpo
        info = _numero_lei("\n".join(pub["_corpo"][:6]))
    if not info:
        return None
    corpo = pub["_corpo"]
    # ementa: primeira linha depois do título da lei no corpo que não é
    # órgão/título/fórmula de sanção
    ementa = ""
    for i, x in enumerate(corpo):
        if LEI_RE.search(norm(x)) and len(x) < 80:
            for y in corpo[i + 1:i + 5]:
                if (len(y) > 25 and not norm(y).startswith("a camara municipal")
                        and not re.match(r"l\s*ei\b", norm(y))):
                    ementa = y
                    break
            if ementa:
                break
    if not ementa:
        candidatas = [x for x in corpo if len(x) > 40
                      and not norm(x).startswith(("art.", "a camara municipal",
                                                  "diario oficial"))
                      and not re.match(r"l\s*ei\b", norm(x))]
        ementa = candidatas[0] if candidatas else ""
    texto = "\n".join(corpo)
    datas = [_data_extenso(x) for x in corpo
             if norm(x).startswith("para de minas,")]
    datas = [d for d in datas if d]
    formula = None
    n = norm(texto)
    if "a sanciono" in n or "sanciono a seguinte lei" in n:
        formula = "sancionada"
    elif "promulgo" in n or "promulgada" in n:
        formula = "promulgada"
    return {**info, "ementa": ementa[:600],
            "data_sancao": datas[-1] if datas else None, "formula": formula}


def _extrair_extrato_leis(pub):
    """EXTRATO DE LEIS: tabela com número e ementa de várias leis
    (ex.: títulos honoríficos de 2026, Leis 7.282-7.327 num ato só)."""
    ano = None
    m = re.search(r"(\d{2})/(\d{2})/(20\d\d)", pub["titulo"])
    if m:
        ano = int(m.group(3))
    leis = []
    corpo = pub["_corpo"]
    for i, x in enumerate(corpo[:-1]):
        if re.fullmatch(r"\d\.\d{3}", x.strip()):
            ementa = corpo[i + 1].strip()
            if len(ementa) > 15 and not re.fullmatch(r"\d\.\d{3}", ementa):
                leis.append({"tipo": "ordinaria",
                             "numero": int(x.replace(".", "")),
                             "ano": ano or int((pub.get("data_publicacao") or "2025")[:4]),
                             "ementa": ementa[:600], "data_sancao": None,
                             "formula": None, "via_extrato": True})
    return leis


def _extrair_errata(pub):
    texto = "\n".join(pub["_corpo"])
    n = norm(texto)
    leis = []
    for m in LEI_RE.finditer(n):
        numero = int(m.group(2).replace(".", ""))
        leis.append({"tipo": "complementar" if m.group(1) else "ordinaria",
                     "numero": numero, "ano": int(m.group(3))})
    # deduplica preservando ordem
    unicas = []
    for lei in leis:
        if lei not in unicas:
            unicas.append(lei)
    audiencia_ref = None
    m = re.search(r"audiencia publica n?[ºo.]?\s*(\d+)\s*/\s*(20\d\d)", n)
    if m:
        audiencia_ref = {"numero": int(m.group(1)), "ano": int(m.group(2))}
    hora = None
    m = re.search(r"leia-se[:\s\"“]*\[?\.*\]?\s*(?:as\s*)?(\d{1,2})(?:[:h](\d{2}))?\s*horas", n)
    if m:
        hora = f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
    trecho = ""
    for x in pub["_corpo"]:
        if LEI_RE.search(norm(x)) or "leia-se" in norm(x) or "onde se le" in norm(x):
            trecho = (trecho + " " + x).strip()
            if len(trecho) > 400:
                break
    return {"leis_citadas": unicas[:6], "audiencia_ref": audiencia_ref,
            "hora_corrigida": hora, "trecho": trecho[:500]}


PROJETO_RE = re.compile(
    r"(projeto de lei complementar|projeto de lei ordinaria|projeto de lei|"
    r"proposta de emenda a lei organica)\s+n?[ºo.]?\s*(\d+)\s*/\s*(20\d\d)")


def _extrair_audiencia(pub):
    corpo = pub["_corpo"]
    texto = "\n".join(corpo)
    n = norm(texto).replace("2.026", "2026").replace("2.025", "2025")
    # tema: linha do OBJETO ou título sem o prefixo de edital
    tema = ""
    for i, x in enumerate(corpo):
        if norm(x).startswith("objeto") and i + 1 < len(corpo):
            tema = corpo[i + 1]
            break
    if not tema or len(tema) > 220:
        m = re.search(r"(para tratar[^.]*)", texto) or \
            re.search(r"(para demonstração[^.]*)", texto) or \
            re.search(r"(para discussão[^.]*)", texto) or \
            re.search(r"(AUDIÊNCIA PÚBLICA PARA [^.\n]*)", texto)
        tema = (m.group(1).strip() if m else
                re.sub(r"(?i)^edital[^A-ZÀ-Ú]*", "", pub["titulo"]).strip())
    data_evento, hora = None, None
    for m in re.finditer(r"(\d{1,2})\s+de\s+([a-zç]+)\s+de\s+(20\d\d)"
                         r"(?:\s*,?\s*(?:as|às)\s*(\d{1,2})(?:[:h](\d{2}))?)?", n):
        if m.group(2) not in MESES:
            continue
        candidata = f"{m.group(3)}-{MESES[m.group(2)]:02d}-{int(m.group(1)):02d}"
        # data do evento é a que vem com hora ou depois de "dia"; a data
        # de assinatura do edital fica no fim e não tem hora
        if m.group(4):
            data_evento = candidata
            hora = f"{int(m.group(4)):02d}:{m.group(5) or '00'}"
            break
        if data_evento is None and "dia" in n[max(0, m.start() - 30):m.start()]:
            data_evento = candidata
    if hora is None:
        m = re.search(r"(?:as|às)\s*(\d{1,2})(?:[:h](\d{2}))?\s*horas", n)
        if m:
            hora = f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
    local = ""
    m = re.search(r"(Plenário da Câmara Municipal de Pará de Minas)", texto)
    if m:
        local = m.group(1).strip()
    else:
        for x in corpo:
            nx = norm(x)
            if ("salao nobre" in nx or "avenida presidente vargas" in nx) \
                    and len(x) < 220 and "assinar" not in nx:
                local = x.strip(" ,.;")
                break
    projeto = None
    m = PROJETO_RE.search(n)
    if m:
        siglas = {"projeto de lei complementar": "PLC",
                  "projeto de lei ordinaria": "PLO",
                  "projeto de lei": None,
                  "proposta de emenda a lei organica": "PELO"}
        projeto = {"sigla": siglas[m.group(1)], "numero": int(m.group(2)),
                   "ano": int(m.group(3))}
    numero_edital = None
    m = re.search(r"audiencia publica n?[ºo.]?\s*(\d+)\s*/\s*(20\d\d)", norm(pub["titulo"]))
    if m:
        numero_edital = {"numero": int(m.group(1)), "ano": int(m.group(2))}
    return {"tema": tema[:400], "data_evento": data_evento, "hora": hora,
            "local": local[:220], "projeto_citado": projeto,
            "edital": numero_edital}


def _conhecidas():
    """Publicações já extraídas: cache local ou site/diario.json."""
    for caminho in (os.path.join(ROOT, "dados", "diario.json"),
                    os.path.join(ROOT, "site", "diario.json")):
        try:
            with open(caminho, encoding="utf-8") as f:
                dados = json.load(f)
            pubs = dados.get("publicacoes") or []
            if pubs:
                return {p["id"]: p for p in pubs}
        except (OSError, ValueError):
            continue
    return {}


def coletar():
    conhecidas = _conhecidas()
    datas = [p["data_publicacao"] for p in conhecidas.values()
             if p.get("data_publicacao")]
    marca = max(datas) if datas else None

    def desde(dias_atras):
        if os.environ.get("RADAR_DIARIO_BACKFILL"):
            return "2025-01-01"
        if not marca:
            return "2025-01-01"
        d = datetime.date.fromisoformat(marca) - datetime.timedelta(days=dias_atras)
        return max(d.isoformat(), "2025-01-01")

    candidatas = {}
    buscas = [
        ("lei", {"cat": 17, "date_start": desde(21)}),
        ("errata", {"cat": 63, "date_start": desde(60)}),
        ("errata", {"cat": 24, "date_start": desde(60)}),
        ("errata", {"cat": 112, "date_start": desde(60)}),
        ("audiencia", {"tit": "AUDIÊNCIA", "date_start": desde(60)}),
        ("lei", {"tit": "LEI Nº", "date_start": desde(21)}),
        ("lei", {"tit": "LEI COMPLEMENTAR", "date_start": desde(21)}),
        ("lei", {"tit": "EXTRATO DE LEIS", "date_start": desde(21)}),
    ]
    for tipo, params in buscas:
        for linha in pesquisar(params):
            linha = dict(linha, _tipo_busca=tipo)
            candidatas.setdefault(linha["id"], linha)

    limite = int(os.environ.get("RADAR_DIARIO_LIMITE", "450"))
    novas = [c for pid, c in sorted(candidatas.items())
             if pid not in conhecidas
             or conhecidas[pid].get("parser_versao", 1) < PARSER_VERSAO]
    # errata só interessa se o título fala de lei/audiência ou é genérica
    # curta ("ERRATA") — nesse caso abre e decide pelo conteúdo, sem guardar
    # nada se for outro assunto.
    def errata_interessa(c):
        t = norm(c["titulo"])
        return ("lei" in t or "audiencia" in t or len(t) <= 12
                or t.startswith("errata") and len(t) <= 40)
    novas = [c for c in novas
             if c["_tipo_busca"] != "errata" or errata_interessa(c)]
    if len(novas) > limite:
        print(f"Diário: {len(novas)} novas acima do limite {limite}; "
              "ficam as mais recentes e o resto entra na próxima coleta",
              file=sys.stderr)
        novas = sorted(novas, key=lambda c: c["id"], reverse=True)[:limite]

    resultado = dict(conhecidas)
    baixadas = descartadas = 0
    for linha in sorted(novas, key=lambda c: c["id"]):
        try:
            pub = _parse_publicacao(linha, _fetch(linha["url"]))
        except Exception as e:
            print(f"Diário {linha['id']}: falhou ({e})", file=sys.stderr)
            continue
        baixadas += 1
        tipo = linha["_tipo_busca"]
        if tipo == "lei":
            if "extrato de leis" in norm(pub["titulo"]):
                leis = _extrair_extrato_leis(pub)
                if not leis:
                    descartadas += 1
                    resultado.pop(linha["id"], None)
                    continue
                pub["leis_extrato"] = leis
            elif re.match(r"\s*(lei\b|anexo|inteiro teor dos anexos)",
                          norm(pub["titulo"])):
                lei = _extrair_lei(pub)
                if not lei:
                    descartadas += 1
                    resultado.pop(linha["id"], None)
                    continue
                pub["lei"] = lei
            else:  # categoria Lei com decreto/outro ato dentro: fora
                descartadas += 1
                resultado.pop(linha["id"], None)
                continue
        elif tipo == "audiencia":
            if "errata" in norm(pub["titulo"]):
                pub["errata"] = _extrair_errata(pub)
                pub["categoria_busca"] = "errata"
            else:
                pub["audiencia"] = _extrair_audiencia(pub)
        else:  # errata
            errata = _extrair_errata(pub)
            if not errata["leis_citadas"] and not errata["audiencia_ref"]:
                descartadas += 1
                resultado.pop(linha["id"], None)
                continue
            pub["errata"] = errata
        pub.pop("_corpo", None)
        pub.pop("_tipo_busca", None)
        pub["categoria_busca"] = pub.get("categoria_busca", tipo)
        pub["parser_versao"] = PARSER_VERSAO
        resultado[pub["id"]] = pub

    publicacoes = sorted(resultado.values(),
                         key=lambda p: (p.get("data_publicacao") or "", p["id"]))
    meta = {
        "fonte": BASE,
        "coletado_em": datetime.datetime.now(
            datetime.timezone(datetime.timedelta(hours=-3))).isoformat(),
        "marca_dagua": max([p["data_publicacao"] for p in publicacoes
                            if p.get("data_publicacao")], default=None),
        "publicacoes": len(publicacoes),
        "leis": sum(1 for p in publicacoes if p.get("lei"))
                + sum(len(p.get("leis_extrato", [])) for p in publicacoes),
        "erratas": sum(1 for p in publicacoes if p.get("errata")),
        "audiencias": sum(1 for p in publicacoes if p.get("audiencia")),
        "baixadas_nesta_coleta": baixadas,
        "descartadas": descartadas,
        "requisicoes": req_count,
        "status": "ok",
    }
    print("diario:", json.dumps(meta, ensure_ascii=False))
    return {"meta": meta, "publicacoes": publicacoes}


if __name__ == "__main__":
    dados = coletar()
    destino = os.path.join(ROOT, "dados", "diario.json")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    print(destino, dados["meta"])
