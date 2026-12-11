#!/usr/bin/env python3
"""Cruzamento lei publicada (Diário) ↔ projeto aprovado (SAPL).

A lei publicada não cita o projeto de origem. O vínculo é inferido por
ementa, tipo, ano e cronologia (aprovação antes da sanção/publicação),
com nível de confiança declarado:
- confirmado: ementa idêntica ou quase idêntica, candidato único;
- provável: semelhança alta mas ementa genérica, substitutivo ou
  concorrência próxima — exibido com ressalva, nunca como fato;
- sem vínculo seguro: a lei é listada sem projeto atribuído.
Atribuição é um-para-um, do maior escore para o menor.
"""
import datetime
import difflib
import re
import unicodedata

STOP = {"de", "da", "do", "das", "dos", "e", "a", "o", "as", "os", "em",
        "no", "na", "nos", "nas", "para", "por", "pelo", "pela", "com",
        "sem", "que", "se", "ao", "aos", "um", "uma", "municipal",
        "municipio", "para-minas", "minas", "outras", "providencias",
        "da-outras", "e-da"}
GENERICA = ("concede titulo", "concede diploma", "denomina", "utilidade publica",
            "subvenc", "contribuicoes", "desafet", "honra ao merito",
            "cidadania honoraria", "dia municipal", "institui o dia")


def norm(s):
    return unicodedata.normalize("NFD", str(s or "")).encode(
        "ascii", "ignore").decode().lower()


def tokens(s):
    palavras = re.findall(r"[a-z0-9][a-z0-9./-]*", norm(s))
    return {p.strip("./-") for p in palavras
            if len(p) > 2 and p not in STOP}


def _similaridade(a, b):
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    dice = 2 * len(ta & tb) / (len(ta) + len(tb))
    seq = difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
    return round(max(dice, seq), 4)


def _generica(ementa):
    e = norm(ementa)
    return any(g in e for g in GENERICA)


def vincular(leis, candidatos):
    """leis: dicts com numero/ano/tipo/ementa/data_sancao/data_publicacao.
    candidatos: dicts com id/sigla/ano/ementa/data_aprovacao.
    Retorna {id_publicacao_lei: {materia_id, nivel, escore}} e conflitos."""
    pares = []
    for lei in leis:
        sigla_esperada = "PLC" if lei["tipo"] == "complementar" else "PLO"
        escores = []
        for cand in candidatos:
            if cand["sigla"] != sigla_esperada:
                continue
            if cand["ano"] > lei["ano"]:
                continue
            aprov = cand.get("data_aprovacao")
            limite = lei.get("data_sancao") or lei.get("data_publicacao")
            if aprov and limite and aprov > limite:
                continue
            escore = _similaridade(lei["ementa"], cand["ementa"])
            if escore >= 0.55:
                dias = None
                if aprov and limite:
                    dias = (datetime.date.fromisoformat(limite)
                            - datetime.date.fromisoformat(aprov)).days
                escores.append((escore, cand, dias))
        escores.sort(key=lambda x: (-x[0], x[2] if x[2] is not None else 99999))
        if not escores:
            continue
        melhor, cand, dias = escores[0]
        segundo = escores[1][0] if len(escores) > 1 else 0.0
        # ementa genérica idêntica em vários projetos (ex.: abertura de
        # crédito especial): a cronologia aprovação→sanção desempata
        proximos = [e for e in escores if e[0] >= 0.98
                    and e[2] is not None and 0 <= e[2] <= 60]
        cronologia_unica = len(proximos) == 1 and proximos[0][1] is cand
        pares.append({"lei": lei, "cand": cand, "escore": melhor,
                      "margem": round(melhor - segundo, 4),
                      "concorrentes": len(escores),
                      "dias_aprovacao_sancao": dias,
                      "cronologia_unica": cronologia_unica})
    pares.sort(key=lambda p: -p["escore"])
    vinculos, leis_usadas, projetos_usados, conflitos = {}, set(), set(), []
    for par in pares:
        lei, cand = par["lei"], par["cand"]
        chave_lei = (lei["numero"], lei["ano"])
        if chave_lei in leis_usadas or cand["id"] in projetos_usados:
            conflitos.append({"lei": f"{lei['numero']}/{lei['ano']}",
                              "materia_id": cand["id"], "escore": par["escore"],
                              "motivo": "lei ou projeto já vinculado a outro par de escore maior"})
            continue
        generica = _generica(lei["ementa"]) or _generica(cand["ementa"])
        if par["escore"] >= 0.92 and par["margem"] >= 0.05 and not generica:
            nivel = "confirmado"
        elif par["escore"] >= 0.98 and par["margem"] >= 0.05:
            # ementa genérica mas idêntica e única (ex.: título honorífico
            # com nome da pessoa): o nome distintivo confirma
            nivel = "confirmado"
        elif par["escore"] >= 0.98 and par.get("cronologia_unica"):
            nivel = "provavel"
        elif par["escore"] >= 0.62 and par["margem"] >= 0.03:
            nivel = "provavel"
        else:
            continue
        vinculos[chave_lei] = {"materia_id": cand["id"], "nivel": nivel,
                               "escore": par["escore"], "margem": par["margem"],
                               "concorrentes": par["concorrentes"],
                               "dias_aprovacao_sancao": par.get("dias_aprovacao_sancao")}
        leis_usadas.add(chave_lei)
        projetos_usados.add(cand["id"])
    return vinculos, conflitos
