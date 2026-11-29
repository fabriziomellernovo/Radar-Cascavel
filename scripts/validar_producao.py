"""Confere as matérias do período e as referências das votações nominais."""
from datetime import date
from coleta_escopo import collect, require
from presencas import ler
import json
from pathlib import Path

def main():
    anos = range(2025, date.today().year + 1)
    pessoas = {p["id"] for p in ler("parlamentares")["rows"]}
    autores = collect("autores", "base/autor", {}, lambda r: True,
                      ["id", "tipo", "object_id", "content_type"])
    autores_ids = {r["id"] for r in autores}
    resumo = {}
    for ano in anos:
        materias = collect(f"materias_{ano}", "materia/materialegislativa", {"ano": ano},
            lambda r: r["ano"] == ano and isinstance(r["autores"], list)
            and set(r["autores"]) <= autores_ids,
            ["id", "numero", "ano", "tipo", "data_apresentacao", "autores"], allow_empty=True)
        filtro = {"data_hora__year": ano}
        def no_ano(r):
            return str(r["data_hora"])[:4] == str(ano)
        resultados = collect(f"resultados_{ano}", "sessao/registrovotacao", filtro, no_ano,
            ["id", "materia", "numero_votos_sim", "numero_votos_nao", "numero_abstencoes"], allow_empty=True)
        votos = collect(f"votos_{ano}", "sessao/votoparlamentar", filtro,
            lambda r: no_ano(r) and r["parlamentar"] in pessoas,
            ["id", "votacao", "parlamentar", "voto"], allow_empty=True)
        ids = {r["id"] for r in resultados}
        require(all(v["votacao"] in ids for v in votos), "Voto sem resultado no recorte")
        pares = {(v["votacao"], v["parlamentar"]) for v in votos}
        require(len(pares) == len(votos), "Voto nominal duplicado")
        resumo[ano] = dict(materias=len(materias), resultados=len(resultados), votos=len(votos))
        print(ano, resumo[ano], flush=True)
    Path("validacao-producao.json").write_text(json.dumps(resumo, indent=2))

if __name__ == "__main__":
    main()
