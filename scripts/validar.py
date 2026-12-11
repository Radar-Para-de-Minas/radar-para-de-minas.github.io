#!/usr/bin/env python3
"""Trava de publicação do Radar.

Compara o data.json recém-gerado com a versão anterior publicada.
Se a coleta vier estranha (vereador faltando, queda grande de
propostas/votos/sessões), sai com erro e o workflow não publica:
o site continua com a última versão boa.

Com --novo-sessoes, confere também o sessoes.json (pauta, itens,
registros de votação). Ata atrasada ou não extraída NÃO bloqueia:
ata pode demorar a ser publicada no SAPL.
"""
import argparse
import json
import os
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


def totals_sessoes(data):
    meta = data.get("meta", {})
    sessoes = data.get("sessoes", [])
    return {
        "sessoes": meta.get("total_sessoes", len(sessoes)),
        "itens": meta.get("total_itens", 0),
        "registros": meta.get("total_registros", 0),
        "votos_nominais": meta.get("total_votos_nominais", 0),
        "atas_publicadas": meta.get("atas_publicadas", 0),
        "atas_extraidas": meta.get("atas_extraidas", 0),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--anterior", required=True)
    parser.add_argument("--novo", required=True)
    parser.add_argument("--anterior-sessoes")
    parser.add_argument("--novo-sessoes")
    parser.add_argument("--anterior-materias")
    parser.add_argument("--novo-materias")
    parser.add_argument("--anterior-diario")
    parser.add_argument("--novo-diario")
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

    if args.novo_sessoes:
        if not os.path.exists(args.novo_sessoes):
            erros.append(f"sessoes.json novo não encontrado: {args.novo_sessoes}")
        else:
            ns = totals_sessoes(load(args.novo_sessoes))
            print("sessoes novo:", ns)
            if ns["sessoes"] < 80:
                erros.append(f"sessões no sessoes.json={ns['sessoes']}, abaixo do piso de 80")
            if ns["itens"] < 900:
                erros.append(f"itens de pauta={ns['itens']}, abaixo do piso de 900")
            if ns["registros"] < 800:
                erros.append(f"registros de votação={ns['registros']}, abaixo do piso de 800")
            if args.anterior_sessoes and os.path.exists(args.anterior_sessoes):
                as_ = totals_sessoes(load(args.anterior_sessoes))
                print("sessoes anterior:", as_)
                if ns["sessoes"] < as_["sessoes"]:
                    erros.append(
                        f"sessões (detalhe) caíram de {as_['sessoes']} para {ns['sessoes']}")
                for campo in ("itens", "registros", "votos_nominais"):
                    limite = int(as_[campo] * 0.98)
                    if ns[campo] < limite:
                        erros.append(
                            f"{campo} (sessões) caíram de {as_[campo]} para {ns[campo]} "
                            f"(limite mínimo {limite})")
                if ns["atas_publicadas"] < as_["atas_publicadas"]:
                    print(f"aviso: atas publicadas caíram de {as_['atas_publicadas']} "
                          f"para {ns['atas_publicadas']} (não bloqueia)")

    # Matérias da Câmara: pisos e queda máxima. Módulo vazio/parado do
    # SAPL (sapl.json) NÃO bloqueia: é justamente o que a seção mostra.
    materias_path = args.novo_materias or os.path.join(
        os.path.dirname(os.path.abspath(args.novo)), "materias.json")
    if os.path.exists(materias_path):
        mm = load(materias_path).get("meta", {})
        print("materias novo:", mm)
        if mm.get("total_materias", 0) < 4000:
            erros.append(f"matérias={mm.get('total_materias')}, abaixo do piso de 4000")
        if mm.get("tramitacoes", 0) < 2000:
            erros.append(f"tramitações={mm.get('tramitacoes')}, abaixo do piso de 2000")
        if mm.get("executivo", 0) < 50:
            erros.append(f"matérias do Executivo={mm.get('executivo')}, abaixo do piso de 50")
        if args.anterior_materias and os.path.exists(args.anterior_materias):
            ma = load(args.anterior_materias).get("meta", {})
            print("materias anterior:", ma)
            for campo in ("total_materias", "tramitacoes", "documentos_acessorios"):
                limite = int(ma.get(campo, 0) * 0.98)
                if mm.get(campo, 0) < limite:
                    erros.append(f"{campo} (matérias) caíram de {ma.get(campo)} "
                                 f"para {mm.get(campo)} (limite mínimo {limite})")
    sapl_path = os.path.join(os.path.dirname(os.path.abspath(args.novo)), "sapl.json")
    if os.path.exists(sapl_path):
        print("sapl novo (não bloqueia):", load(sapl_path).get("meta", {}))

    # Agenda (comissões/reuniões): piso simples, se o arquivo existir.
    # Nenhum evento futuro cadastrado NÃO é erro.
    agenda_path = os.path.join(os.path.dirname(os.path.abspath(args.novo)), "agenda.json")
    if os.path.exists(agenda_path):
        am = load(agenda_path).get("meta", {})
        print("agenda novo:", am)
        if am.get("total_reunioes_comissoes", 0) < 50:
            erros.append(f"reuniões de comissões={am.get('total_reunioes_comissoes')}, "
                         "abaixo do piso de 50")
        if am.get("total_comissoes", 0) < 1:
            erros.append("nenhuma comissão na agenda")

    # Diário Oficial: leis/audiências com piso e queda máxima; conflito
    # de vínculo/duplicidade bloqueia. Coleta que falhou e reaproveitou
    # a versão anterior não bloqueia (contagens iguais).
    diario_path = args.novo_diario or os.path.join(
        os.path.dirname(os.path.abspath(args.novo)), "diario.json")
    if os.path.exists(diario_path):
        diario = load(diario_path)
        dm = diario.get("meta", {})
        print("diario novo:", {k: dm.get(k) for k in
              ("leis", "vinculos_confirmados", "vinculos_provaveis",
               "leis_sem_vinculo", "aguardando_publicacao", "audiencias",
               "status_coleta")})
        if dm.get("leis", 0) < 200:
            erros.append(f"leis do Diário={dm.get('leis')}, abaixo do piso de 200")
        if dm.get("audiencias", 0) < 5:
            erros.append(f"audiências do Diário={dm.get('audiencias')}, abaixo do piso de 5")
        chaves = [(l["numero"], l["ano"]) for l in diario.get("leis", [])]
        if len(chaves) != len(set(chaves)):
            erros.append("duplicidade de número/ano de lei no Diário")
        projetos = [l["vinculo"]["materia_id"] for l in diario.get("leis", [])
                    if l.get("vinculo")]
        if len(projetos) != len(set(projetos)):
            erros.append("projeto vinculado a duas leis")
        if dm.get("conflitos"):
            print(f"aviso: {len(dm['conflitos'])} conflito(s) de vínculo/duplicidade "
                  "registrados no diario.json (não bloqueia; conferir)")
        if args.anterior_diario and os.path.exists(args.anterior_diario):
            da = load(args.anterior_diario).get("meta", {})
            print("diario anterior:", {k: da.get(k) for k in ("leis", "audiencias")})
            for campo in ("leis", "audiencias"):
                limite = int(da.get(campo, 0) * 0.98)
                if dm.get(campo, 0) < limite:
                    erros.append(f"{campo} (Diário) caíram de {da.get(campo)} "
                                 f"para {dm.get(campo)} (limite mínimo {limite})")

    if erros:
        print("VALIDAÇÃO FALHOU — não publicar:", file=sys.stderr)
        for erro in erros:
            print("-", erro, file=sys.stderr)
        return 1
    print("Validação OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
