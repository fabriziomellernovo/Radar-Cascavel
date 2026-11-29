"""Gera a seção de mandatos a partir das bases já coletadas, sem acesso à rede."""
import json
from datetime import date
from html import escape
from pathlib import Path

BASE = "https://sapl.cascavel.pr.leg.br"


def registros(pasta, nome, fonte):
    dados = json.loads((pasta / f"{nome}.json").read_text(encoding="utf-8"))
    linhas = dados["rows"]
    ids = [linha["id"] for linha in linhas]
    if (dados["source"] != fonte or dados["total"] != len(linhas)
            or not linhas or len(set(ids)) != len(ids)
            or any(type(i) is not int or i <= 0 for i in ids)):
        raise ValueError(f"Base divergente: {nome}")
    return linhas


def formatar_data(valor):
    return date.fromisoformat(valor).strftime("%d/%m/%Y") if valor else "Não informada"


def secao_mandatos(pasta, relatorio):
    escopo = relatorio["mandatos"]
    legislatura = escopo["params"]["legislatura"]
    if type(legislatura) is not int or escopo["sample_matches"] is not True:
        raise ValueError("Legislatura sem validação")
    mandatos = registros(pasta, "mandatos", f"{BASE}/api/parlamentares/mandato/?legislatura={legislatura}")
    pessoas = registros(pasta, "parlamentares", f"{BASE}/api/parlamentares/parlamentar/?")
    nomes = {p["id"]: p["nome_parlamentar"] for p in pessoas}
    if len(mandatos) != escopo["total_entries"]:
        raise ValueError("Cobertura de mandatos divergente")
    linhas = []
    for mandato in sorted(mandatos, key=lambda m: (nomes[m["parlamentar"]].casefold(), m["id"])):
        titular = mandato["titular"]
        nome = nomes[mandato["parlamentar"]].strip()
        inicio, fim = mandato["data_inicio_mandato"], mandato["data_fim_mandato"]
        if (mandato["legislatura"] != legislatura or type(titular) is not bool
                or not nome or (inicio and fim and inicio > fim)):
            raise ValueError(f"Mandato inconsistente: {mandato['id']}")
        url = f"{BASE}/api/parlamentares/mandato/{mandato['id']}/"
        linhas.append(f'<tr><th scope="row"><a href="{url}">{escape(nome)}</a></th>'
                      f'<td>{"Titular" if titular else "Suplente"}</td>'
                      f'<td>{formatar_data(inicio)}</td><td>{formatar_data(fim)}</td></tr>')
    return (f'<section><h2>Mandatos</h2><table><caption>{len(linhas)} registros na '
            f'{legislatura}ª legislatura</caption><thead><tr><th>Parlamentar</th>'
            '<th>Condição no cadastro</th><th>Início registrado</th><th>Fim registrado</th>'
            '</tr></thead><tbody>' + ''.join(linhas) + '</tbody></table></section>')


if __name__ == "__main__":
    print(secao_mandatos(Path("staging"), json.loads(Path("scope-report.json").read_text())))
