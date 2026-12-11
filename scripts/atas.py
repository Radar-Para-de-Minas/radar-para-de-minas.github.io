#!/usr/bin/env python3
"""Extração fiel de trechos das atas em PDF do SAPL, só com a
biblioteca padrão (o robô diário não instala pacotes).

As atas são PDFs gerados pelo Google Docs (Skia): texto em glifos
com mapa ToUnicode por fonte. Este módulo lê os objetos do PDF,
segue a ordem das páginas (/Kids), decodifica os operadores Tj/TJ
com o ToUnicode de cada fonte e devolve o texto corrido.

Depois, `secoes_da_ata` separa o texto pelos títulos que a própria
ata usa (DISCUSSÃO DE PROJETOS, TRIBUNA LIVRE, ORADORES INSCRITOS
etc.). Não há resumo por IA: são trechos fiéis do documento oficial,
apenas recortados e com espaços normalizados. Se algo falhar, quem
chama recebe exceção e marca a sessão como não extraída — o link
para a ata oficial continua no site.
"""
import re
import zlib

# Títulos de seção como aparecem nas atas (maiúsculas, seguidos de ":").
TITULOS = [
    "LEITURA DE CORRESPONDÊNCIAS E COMUNICAÇÕES",
    "LEITURA DE CORRESPONDÊNCIAS",
    "CORRESPONDÊNCIAS E COMUNICAÇÕES",
    "LEITURA DE PARECERES",
    "APRESENTAÇÃO DE PROPOSIÇÕES",
    "DISCUSSÃO DE PROJETOS",
    "DISCUSSÃO E VOTAÇÃO DE PROJETOS",
    "TRIBUNA LIVRE",
    "ORADORES INSCRITOS",
    "VOTAÇÃO DE REQUERIMENTOS",
    "REQUERIMENTOS",
    "ORDEM DO DIA PARA A REUNIÃO SEGUINTE",
    "ORDEM DO DIA",
    "EXPEDIENTE",
    "CONSIDERAÇÕES FINAIS",
]
_TITULO_RE = re.compile(
    "(" + "|".join(re.escape(t) for t in sorted(TITULOS, key=len, reverse=True)) + r")\s*:")


def _stream(obj):
    m = re.search(rb"stream\r?\n(.*)endstream", obj, re.S)
    if not m:
        return b""
    bruto = m.group(1).rstrip(b"\r\n")
    try:
        return zlib.decompress(bruto)
    except zlib.error:
        return bruto


def _cmap(dados):
    """Mapa código do glifo -> texto, de um ToUnicode CMap."""
    mapa = {}
    for secao in re.findall(rb"beginbfchar(.*?)endbfchar", dados, re.S):
        for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", secao):
            mapa[int(a, 16)] = bytes.fromhex(b.decode()).decode("utf-16-be", "replace")
    for secao in re.findall(rb"beginbfrange(.*?)endbfrange", dados, re.S):
        for a, b, c in re.findall(
                rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", secao):
            a, b, c = int(a, 16), int(b, 16), int(c, 16)
            for i in range(b - a + 1):
                mapa[a + i] = chr(c + i)
        for a, _b, arr in re.findall(
                rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", secao, re.S):
            for i, v in enumerate(re.findall(rb"<([0-9A-Fa-f]+)>", arr)):
                mapa[int(a, 16) + i] = bytes.fromhex(v.decode()).decode("utf-16-be", "replace")
    return mapa


def _decodificar_hex(hexstr, mapa):
    bs = bytes.fromhex(re.sub(r"\s", "", hexstr))
    if mapa and len(bs) % 2 == 0:
        return "".join(mapa.get(int.from_bytes(bs[i:i + 2], "big"), "")
                       for i in range(0, len(bs), 2))
    return bs.decode("latin1", "replace")


def extrair_texto(pdf):
    """Texto corrido do PDF, na ordem das páginas e dos operadores."""
    objs = {int(m.group(1)): m.group(2)
            for m in re.finditer(rb"(\d+)\s+\d+\s+obj(.*?)endobj", pdf, re.S)}
    if not objs:
        raise ValueError("PDF sem objetos legíveis")
    fontes = {}
    for num, obj in objs.items():
        m = re.search(rb"/ToUnicode\s+(\d+)\s+\d+\s+R", obj)
        if m and int(m.group(1)) in objs:
            fontes[num] = _cmap(_stream(objs[int(m.group(1))]))
    paginas = []
    for obj in objs.values():
        if re.search(rb"/Type\s*/Pages", obj):
            kids = re.search(rb"/Kids\s*\[(.*?)\]", obj, re.S)
            if kids:
                paginas = [int(x) for x in re.findall(rb"(\d+)\s+\d+\s+R", kids.group(1))]
    if not paginas:
        paginas = [n for n, o in objs.items() if re.search(rb"/Type\s*/Page[^s]", o)]
    partes = []
    for num in paginas:
        obj = objs.get(num, b"")
        mapa_fonte = {nome.decode(): fontes.get(int(ref), {})
                      for nome, ref in re.findall(rb'/(F\w+)\s+(\d+)\s+\d+\s+R', obj)}
        m = re.search(rb"/Contents\s+(\d+)\s+\d+\s+R", obj)
        arr = re.search(rb"/Contents\s*\[(.*?)\]", obj, re.S)
        refs = [int(m.group(1))] if m else (
            [int(x) for x in re.findall(rb"(\d+)\s+\d+\s+R", arr.group(1))] if arr else [])
        atual = {}
        for ref in refs:
            conteudo = _stream(objs.get(ref, b"")).decode("latin1")
            for tok in re.finditer(
                    r"/(F\w+)\s+[\d.]+\s+Tf"
                    r"|<([0-9A-Fa-f\s]+)>\s*Tj"
                    r"|\[(.*?)\]\s*TJ"
                    r"|\((?:\\.|[^()\\])*\)\s*Tj",
                    conteudo, re.S):
                if tok.group(1):
                    atual = mapa_fonte.get(tok.group(1), {})
                elif tok.group(2):
                    partes.append(_decodificar_hex(tok.group(2), atual))
                elif tok.group(3) is not None:
                    for h in re.findall(r"<([0-9A-Fa-f\s]+)>", tok.group(3)):
                        partes.append(_decodificar_hex(h, atual))
                else:
                    s = tok.group(0)[1:tok.group(0).rfind(")")]
                    partes.append(s.encode("latin1", "replace").decode("unicode_escape"))
        partes.append("\n")
    texto = re.sub(r"\s+", " ", "".join(partes)).strip()
    if len(texto) >= 300:
        return texto
    # Reserva para atas geradas pelo Word: páginas/objetos comprimidos
    # (ObjStm), texto em strings literais WinAnsi dentro de TJ/Tj e
    # alguns glifos em hexadecimal com ToUnicode. Varre os streams na
    # ordem do arquivo, que nas atas conferidas é a ordem das páginas.
    texto = _extrair_streams(pdf)
    if len(texto) < 300:
        raise ValueError(f"texto extraído curto demais ({len(texto)} caracteres)")
    return texto


def _desescapar(s):
    s = re.sub(r"\\([0-7]{1,3})", lambda m: chr(int(m.group(1), 8)), s)
    s = (s.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")
           .replace("\\n", " ").replace("\\r", " ").replace("\\t", " "))
    return s.encode("latin1", "replace").decode("cp1252", "replace")


def _extrair_streams(pdf):
    streams = []
    for bruto in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        try:
            streams.append(zlib.decompress(bruto.rstrip(b"\r\n")))
        except zlib.error:
            continue
    mapas = [_cmap(s) for s in streams if b"begincmap" in s]
    mapa = mapas[0] if mapas else {}
    partes = []
    for dados in streams:
        conteudo = dados.decode("latin1")
        if not re.search(r"\bTJ\b|\bTj\b", conteudo):
            continue
        for tok in re.finditer(
                r"\[(.*?)\]\s*TJ|\((?:\\.|[^()\\])*\)\s*Tj|<([0-9A-Fa-f\s]+)>\s*Tj",
                conteudo, re.S):
            if tok.group(1) is not None:
                for parte in re.finditer(r"\((?:\\.|[^()\\])*\)|<([0-9A-Fa-f\s]+)>|(-?\d+(?:\.\d+)?)",
                                         tok.group(1)):
                    if parte.group(2):
                        if float(parte.group(2)) < -180:
                            partes.append(" ")
                    elif parte.group(1):
                        partes.append(_decodificar_hex(parte.group(1), mapa))
                    else:
                        partes.append(_desescapar(parte.group(0)[1:-1]))
            elif tok.group(2):
                partes.append(_decodificar_hex(tok.group(2), mapa))
            else:
                partes.append(_desescapar(tok.group(0)[1:tok.group(0).rfind(")")]))
        partes.append("\n")
    return re.sub(r"\s+", " ", "".join(partes)).strip()


def secoes_da_ata(texto, limite_secao=7000, limite_total=18000):
    """Recorta o texto pelos títulos da própria ata.

    Devolve (secoes, truncado). A abertura (antes do primeiro título)
    entra sem título oficial — quem exibe rotula como abertura.
    Trechos são fiéis; só espaços são normalizados. Se passar dos
    limites, corta e sinaliza, com o link para a ata completa.
    """
    cortes = [(m.start(), m.end(), m.group(1)) for m in _TITULO_RE.finditer(texto)]
    bruto = []
    if cortes:
        abertura = texto[:cortes[0][0]].strip()
        if abertura:
            bruto.append((None, abertura))
        for i, (_ini, fim, titulo) in enumerate(cortes):
            fim_texto = cortes[i + 1][0] if i + 1 < len(cortes) else len(texto)
            corpo = texto[fim:fim_texto].strip()
            if corpo:
                bruto.append((titulo.title(), corpo))
    else:
        bruto.append((None, texto))
    secoes, total, truncado = [], 0, False
    for titulo, corpo in bruto:
        if total >= limite_total:
            truncado = True
            break
        if len(corpo) > limite_secao:
            corpo = corpo[:limite_secao].rsplit(" ", 1)[0] + " […]"
            truncado = True
        if total + len(corpo) > limite_total:
            corpo = corpo[:limite_total - total].rsplit(" ", 1)[0] + " […]"
            truncado = True
        secoes.append({"titulo": titulo, "texto": corpo})
        total += len(corpo)
    return secoes, truncado
