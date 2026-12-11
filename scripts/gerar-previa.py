#!/usr/bin/env python3
"""Gera radar-para-de-minas-preview.html: o site inteiro num arquivo
só (CSS, JS e os três JSON embutidos), para abrir no celular sem
servidor. É só prévia local; o site publicado usa os arquivos
separados de site/, com sessões/agenda carregados sob demanda."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def ler(nome):
    with open(os.path.join(SITE, nome), encoding="utf-8") as f:
        return f.read()


def main():
    html = ler("index.html")
    dados = {
        "__RADAR_DATA__": json.loads(ler("data.json")),
        "__RADAR_SESSOES__": json.loads(ler("sessoes.json")),
        "__RADAR_AGENDA__": json.loads(ler("agenda.json")),
        "__RADAR_MATERIAS__": json.loads(ler("materias.json")),
        "__RADAR_DETALHE_2025__": json.loads(ler("materias-detalhe-2025.json")),
        "__RADAR_DETALHE_2026__": json.loads(ler("materias-detalhe-2026.json")),
        "__RADAR_SAPL__": json.loads(ler("sapl.json")),
        "__RADAR_DIARIO__": json.loads(ler("diario.json")),
    }
    embutido = "<script>window." + ";window.".join(
        f"{k}={json.dumps(v, ensure_ascii=False).replace(chr(60)+'/script', chr(60)+'\\\\/script')}" for k, v in dados.items()) + ";</script>"
    html = html.replace('<link rel="stylesheet" href="style.css">',
                        "<style>\n" + ler("style.css") + "\n</style>")
    html = html.replace('<script src="app.js"></script>',
                        embutido + "\n<script>\n" + ler("app.js") + "\n</script>")
    destino = os.path.join(ROOT, "radar-para-de-minas-preview.html")
    with open(destino, "w", encoding="utf-8") as f:
        f.write(html)
    print(destino, os.path.getsize(destino), "bytes")


if __name__ == "__main__":
    main()
