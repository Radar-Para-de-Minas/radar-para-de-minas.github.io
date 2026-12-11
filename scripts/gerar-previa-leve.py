#!/usr/bin/env python3
"""Prévia leve (<600 KB) para abrir no celular: recorte representativo
com aviso. Últimas sessões, matérias recentes + Executivo + aguardando,
detalhe só dessas matérias, agenda e contadores do SAPL completos."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
def ler(n):
    with open(os.path.join(SITE, n), encoding="utf-8") as f: return json.load(f)
def main():
    D, S, A, M, SP = (ler("data.json"), ler("sessoes.json"), ler("agenda.json"),
                      ler("materias.json"), ler("sapl.json"))
    D["propostas"] = D["propostas"][:60]
    S["sessoes"] = S["sessoes"][-4:]
    for s in S["sessoes"]:
        for sec in (s.get("ata") or {}).get("secoes", []):
            if len(sec.get("texto", "")) > 800:
                sec["texto"] = sec["texto"][:800] + " […]"
    mats = M["materias"]
    escolhidas, vistos = [], set()
    for grupo in (mats[:40],
                  [m for m in mats if "executivo" in m["categorias"]][:40],
                  [m for m in mats if m["aguardando_executivo"]][:10]):
        for m in grupo:
            if m["id"] not in vistos:
                vistos.add(m["id"]); escolhidas.append(m)
    M["materias"] = escolhidas
    detalhe = {}
    for ano in (2025, 2026):
        bruto = ler(f"materias-detalhe-{ano}.json")["detalhe"]
        detalhe[ano] = {"meta": {"ano": ano},
                        "detalhe": {str(m["id"]): bruto[str(m["id"])]
                                    for m in escolhidas
                                    if m["ano"] == ano and str(m["id"]) in bruto}}
    A["reunioes"] = A.get("reunioes", [])[:30]
    dados = {"__RADAR_DATA__": D, "__RADAR_SESSOES__": S, "__RADAR_AGENDA__": A,
             "__RADAR_MATERIAS__": M, "__RADAR_DETALHE_2025__": detalhe[2025],
             "__RADAR_DETALHE_2026__": detalhe[2026], "__RADAR_SAPL__": SP}
    with open(os.path.join(SITE, "index.html"), encoding="utf-8") as f: html = f.read()
    with open(os.path.join(SITE, "style.css"), encoding="utf-8") as f: css = f.read()
    with open(os.path.join(SITE, "app.js"), encoding="utf-8") as f: js = f.read()
    emb = "<script>window." + ";window.".join(
        f"{k}={json.dumps(v, ensure_ascii=False).replace('</script', '<\\\\/script')}"
        for k, v in dados.items()) + ";</script>"
    html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + css + "\n</style>")
    html = html.replace('<script src="app.js"></script>', emb + "\n<script>\n" + js + "\n</script>")
    aviso = ('<p style="background:#fff3cd;padding:10px;margin:0;font:14px sans-serif">'
             'Prévia leve para conferência: últimas 4 sessões, matérias recentes, do Executivo e '
             'aguardando resposta. O site completo tem todas as sessões e matérias.</p>')
    html = html.replace("<body>", "<body>" + aviso, 1)
    destino = os.path.join(ROOT, "radar-previa-leve.html")
    with open(destino, "w", encoding="utf-8") as f: f.write(html)
    print(destino, os.path.getsize(destino), "bytes;", len(escolhidas), "matérias no recorte")
if __name__ == "__main__":
    main()
