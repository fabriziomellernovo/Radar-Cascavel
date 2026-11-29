"""Reconcilia os totais oficiais com os registros nominais do mesmo resultado."""
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

CAMPOS = {"sim": "numero_votos_sim", "nao": "numero_votos_nao",
          "abstencao": "numero_abstencoes"}


def categoria(valor):
    return "".join(c for c in unicodedata.normalize("NFD", valor.strip().lower())
                   if not unicodedata.combining(c))


def conferir(resultados, votos):
    por_id = {r["id"]: r for r in resultados}
    if len(por_id) != len(resultados):
        raise ValueError("Resultado duplicado")
    contagens = defaultdict(Counter)
    pares = set()
    for v in votos:
        rid = v["votacao"]
        par = rid, v["parlamentar"]
        if rid not in por_id or par in pares:
            raise ValueError("Referência nominal inválida ou duplicada")
        pares.add(par)
        contagens[rid][categoria(v["voto"])] += 1
    divergencias = []
    for rid, r in por_id.items():
        totais = {k: r[c] for k, c in CAMPOS.items()}
        if any(type(n) is not int or n < 0 for n in totais.values()):
            divergencias.append({"resultado": rid, "motivo": "total inválido"})
        elif rid in contagens:
            contagem = contagens[rid]
            if contagem.keys() - CAMPOS.keys() - {"nao votou"}:
                divergencias.append({"resultado": rid, "motivo": "categoria nominal requer conferência"})
            elif any(contagem[k] != n for k, n in totais.items()):
                divergencias.append({"resultado": rid, "motivo": "total e lista nominal divergem"})
    return {"resultados": len(resultados), "registros_nominais": len(votos),
            "registros_nao_votou": sum(c["nao votou"] for c in contagens.values()),
            "com_lista_nominal": len(contagens), "sem_lista_nominal": len(resultados) - len(contagens),
            "divergencias": divergencias}


def base(nome, esperado):
    dados = json.loads((Path("staging") / (nome + ".json")).read_text())
    if len(dados["rows"]) != dados["total"] or dados["total"] != esperado:
        raise ValueError("Cobertura divergente: " + nome)
    return dados["rows"]


def main():
    resumo = json.loads(Path("validacao-producao.json").read_text())
    corte = json.loads(Path("cobertura.json").read_text())["data_de_corte"]
    anos = {str(a) for a in range(2025, int(corte[:4]) + 1)}
    if set(resumo) != anos:
        raise ValueError("Anos da produção divergentes")
    relatorio = {}
    for ano, contagens in resumo.items():
        resultados = base("resultados_" + ano, contagens["resultados"])
        votos = base("votos_" + ano, contagens["votos"])
        relatorio[ano] = conferir(resultados, votos)
    Path("conferencia-votacoes.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2))
    if any(r["divergencias"] for r in relatorio.values()):
        raise SystemExit("Resultados pendentes de conferência oficial")


if __name__ == "__main__":
    main()
