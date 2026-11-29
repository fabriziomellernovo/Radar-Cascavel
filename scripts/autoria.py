"""Relaciona matérias a parlamentares pelo tipo de autor declarado pelo SAPL."""
import json
from pathlib import Path

from coleta_escopo import collect, require
from presencas import ler


def mapear(tipos, autores, pessoas):
    por_tipo = {t["id"]: t for t in tipos}
    parlamentares = [t for t in tipos if t["descricao"].strip().casefold() in
                     {"parlamentar", "vereador", "vereadora", "vereador(a)"}]
    require(len(parlamentares) == 1, "Tipo parlamentar ambíguo ou ausente")
    tipo = parlamentares[0]
    require(type(tipo["content_type"]) is int, "Modelo parlamentar indefinido")
    mapeamento = {}
    for autor in autores:
        t = por_tipo[autor["tipo"]]
        require(autor["content_type"] == t["content_type"], "Modelo de autor divergente")
        pid = None
        if t["id"] == tipo["id"]:
            pid = autor["object_id"]
            require(type(pid) is int and pid in pessoas, "Autor parlamentar sem cadastro")
        mapeamento[autor["id"]] = pid
    return mapeamento


def vinculos(materias, mapa):
    registros = []
    for m in materias:
        ids = m["autores"]
        require(len(ids) == len(set(ids)), "Autor duplicado na matéria")
        pids = [mapa[a] for a in ids if mapa[a] is not None]
        require(len(pids) == len(set(pids)), "Parlamentar duplicado na matéria")
        registros.append({"materia": m["id"], "parlamentares": pids,
                          "outros_autores": len(ids) - len(pids), "total_autores": len(ids)})
    return registros


def main():
    tipos = collect("tipos_autor", "base/tipoautor", {},
                    lambda r: isinstance(r["descricao"], str) and bool(r["descricao"].strip()),
                    ["id", "descricao", "content_type"])
    mapa = mapear(tipos, ler("autores")["rows"], {p["id"] for p in ler("parlamentares")["rows"]})
    anos = json.loads(Path("validacao-producao.json").read_text())
    relatorio = {}
    for ano, resumo in anos.items():
        materias = ler(f"materias_{ano}")["rows"]
        require(len(materias) == resumo["materias"], "Cobertura de matérias divergente")
        relatorio[ano] = vinculos(materias, mapa)
    Path("autoria.json").write_text(json.dumps(relatorio, ensure_ascii=False))


if __name__ == "__main__":
    main()
