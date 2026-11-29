"""Indexa menções territoriais explícitas e pedidos com ementas textualmente iguais."""
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date
from html import unescape
from pathlib import Path

from coleta_escopo import collect, require
from presencas import ler

PALAVRA = r"[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[-'][A-Za-zÀ-ÖØ-öø-ÿ]+)?"
NOME = rf"{PALAVRA}(?:\s+(?:(?:de|da|do|das|dos|e)\s+)?{PALAVRA}){{0,8}}"
LOCAL = re.compile(rf"\b(?P<tipo>(?i:rua|avenida|travessa|bairro))\s+(?P<nome>{NOME})(?=$|[,;:.!?)]|\s+(?:no|na|nos|nas|em|entre|próximo|próxima|para|junto|com|e\s+(?i:rua|avenida|bairro|travessa))\b)")
CONTATO = re.compile(r"@|https?://|www\.|\b(?:fone|celular|telefone|whatsapp|contato|e-mail|cpf|cep)\b|\d[\s().+-]*\d[\s().+-]*\d[\d\s().+-]{4,}\d", re.I)


def chave(texto):
    return " ".join(unicodedata.normalize("NFC", texto).casefold().split())


def analisar(ementa):
    texto = " ".join(unescape(re.sub(r"<[^>]+>", " ", ementa)).split())
    locais = {}
    if not CONTATO.search(texto):
        for m in LOCAL.finditer(texto):
            rotulo = m["tipo"].capitalize() + " " + m["nome"]
            locais[chave(rotulo)] = rotulo
    assinatura = hashlib.sha256(chave(texto).encode()).hexdigest() if texto else None
    return list(locais.values()), assinatura


def main():
    tipos = collect("tipos_materia", "materia/tipomaterialegislativa", {},
                    lambda r: isinstance(r["descricao"], str), ["id", "sigla", "descricao"])
    pedidos = {t["id"] for t in tipos if chave(t["descricao"]) in {"indicação", "requerimento"}}
    require(bool(pedidos), "Tipos oficiais de pedidos não identificados")
    resumo = json.loads(Path("validacao-producao.json").read_text())
    documentos = []
    grupos = defaultdict(list)
    for ano in resumo:
        base = {m["id"]: m for m in ler("materias_" + ano)["rows"]}
        require(len(base) == resumo[ano]["materias"], "Cobertura de matérias divergente")

        def projetar(r):
            original = base.get(r["id"])
            require(original and all(r[k] == v for k, v in original.items()),
                    "Matéria diverge da base legislativa")
            require(isinstance(r["ementa"], str), "Formato de ementa inesperado")
            locais, assinatura = analisar(r["ementa"])
            r["locais"] = locais
            r["assinatura"] = assinatura if r["tipo"] in pedidos else None
            return True

        linhas = collect("territorio_" + ano, "materia/materialegislativa",
                         {"ano": ano, "page_size": 250}, projetar,
                         ["id", "locais", "assinatura"], expected=len(base), allow_empty=True)
        for linha in linhas:
            m = base[linha["id"]]
            dia = date.fromisoformat(m["data_apresentacao"]).isoformat()
            documentos.append({"id": m["id"], "data": dia, "locais": linha["locais"]})
            if linha["assinatura"]:
                grupos[linha["assinatura"]].append({"id": m["id"], "data": dia})

    saida = {"documentos": documentos, "ementas_iguais": [g for g in grupos.values() if len(g) > 1]}
    Path("territorio.json").write_text(json.dumps(saida, ensure_ascii=False))


if __name__ == "__main__":
    main()
