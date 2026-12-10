#!/usr/bin/env python3
"""Trava de publicação do Radar.

Compara o data.json recém-gerado com a versão anterior publicada.
Se a coleta vier estranha (vereador faltando, queda grande de
propostas/votos/sessões), sai com erro e o workflow não publica:
o site continua com a última versão boa.
"""
import argparse
import json
import sys


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def totals(data):
    return {
        "vereadores": len(data.get("vereadores", [])),
        "propostas": len(data.get("propostas", [])),
        "sessoes": data.get("meta", {}).get("total_sessoes", 0),
        "votos": sum(v.get("votos", {}).get("total", 0)
                     for v in data.get("vereadores", [])),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--anterior", required=True)
    parser.add_argument("--novo", required=True)
    args = parser.parse_args()

    anterior = load(args.anterior)
    novo = load(args.novo)
    a = totals(anterior)
    n = totals(novo)
    erros = []

    ids_anterior = {v["id"] for v in anterior.get("vereadores", [])}
    ids_novo = {v["id"] for v in novo.get("vereadores", [])}
    if ids_novo != ids_anterior:
        erros.append(
            f"conjunto de vereadores mudou: antes {sorted(ids_anterior)}, "
            f"agora {sorted(ids_novo)}"
        )
    if n["vereadores"] != 17:
        erros.append(f"vereadores={n['vereadores']}, esperado 17")
    if n["sessoes"] < a["sessoes"]:
        erros.append(f"sessões caíram de {a['sessoes']} para {n['sessoes']}")
    for campo in ("propostas", "votos"):
        limite = int(a[campo] * 0.98)
        if n[campo] < limite:
            erros.append(
                f"{campo} caíram de {a[campo]} para {n[campo]} "
                f"(limite mínimo {limite})"
            )
    if n["propostas"] < 3000:
        erros.append(f"propostas={n['propostas']}, abaixo do piso de 3000")
    if n["sessoes"] < 80:
        erros.append(f"sessões={n['sessoes']}, abaixo do piso de 80")

    print("anterior:", a)
    print("novo:", n)
    if erros:
        print("VALIDAÇÃO FALHOU — não publicar:", file=sys.stderr)
        for erro in erros:
            print("-", erro, file=sys.stderr)
        return 1
    print("Validação OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
