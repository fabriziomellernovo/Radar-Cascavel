"""Renderiza sessões, listas de presença, ocorrências e votações a partir dos artefatos."""
from collections import defaultdict
from html import escape

from acesso import BASE
from coleta_escopo import require
from conferir_votacoes import conferir
from presencas import conferir_lista


def lista_nomes(ids, pessoas):
    return ", ".join(sorted((escape(pessoas[i]) for i in ids), key=str.casefold))


def sessoes_html(cobertura, ocorrencias, pessoas):
    situacoes = {"com_texto": "Texto registrado", "registro_sem_texto": "Registro sem texto",
                 "sem_registro_no_sapl": "Sem registro de ocorrência no SAPL"}
    sessoes = [s for s in cobertura["sessoes"] if s["situacao"] != "fora_do_recorte"]
    por_id = {o["sessao"]: situacoes[o["situacao"]] for o in ocorrencias["sessoes"]}
    require(cobertura["cobertura_integral_de_consulta"] and cobertura["pendentes"] == 0
            and cobertura["data_de_corte"] == ocorrencias["data_de_corte_das_sessoes"]
            and ocorrencias["execucao_base"] == cobertura["execucao_base"]
            and len(sessoes) == len(por_id) == len(ocorrencias["sessoes"]) == cobertura["elegiveis"]
            and set(por_id) == {s["id"] for s in sessoes}, "Cobertura das sessões divergente")
    linhas = []
    for s in sorted(sessoes, key=lambda s: (s["data"], s["id"]), reverse=True):
        sid = s["id"]
        lista = conferir_lista(sid, pessoas)
        require((s["situacao"] == "com_lista" and len(lista) == s["registros"] > 0)
                or (s["situacao"] == "sem_registro_no_sapl" and not lista), "Lista divergente")
        nomes = lista_nomes([p["parlamentar"] for p in lista], pessoas) if lista else "Lista não informada"
        linhas.append(f'<details><summary>{escape(s["data"])} · Sessão {sid}</summary>'
                      f'<p>Presenças registradas: {nomes}</p><p>{por_id[sid]}</p>'
                      f'<a href="{BASE}/sessao/{sid}/resumo">Resumo oficial da sessão</a></details>')
    return "".join(linhas)


def votacoes_html(resultados, votos, pessoas):
    rel = conferir(resultados, votos)
    require(not rel["divergencias"], "Totais oficiais divergentes")
    por_resultado = defaultdict(list)
    for v in votos:
        por_resultado[v["votacao"]].append((pessoas[v["parlamentar"]], v["voto"]))
    linhas = []
    for r in sorted(resultados, key=lambda r: r["id"], reverse=True):
        rid = r["id"]
        lista = por_resultado[rid]
        nomes = "".join(f"<li>{escape(p)} · {escape(v)}</li>" for p, v in sorted(lista))
        materia = r["materia"]
        require(type(materia) is int and materia > 0, "Matéria sem referência")
        linhas.append(f'<details><summary>Votação {rid} · Matéria {materia}</summary>'
                      f'<p>Sim: {r["numero_votos_sim"]} · Não: {r["numero_votos_nao"]} · '
                      f'Abstenções: {r["numero_abstencoes"]}</p>'
                      + (f"<ul>{nomes}</ul>" if lista else "<p>Lista nominal não informada</p>")
                      + f'<a href="{BASE}/api/sessao/registrovotacao/{rid}/">Resultado oficial</a> · '
                      f'<a href="{BASE}/materia/{materia}">Matéria no SAPL</a></details>')
    return "".join(linhas)
