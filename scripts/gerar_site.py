"""Monta uma edição estática somente após conciliar os artefatos do mesmo lote."""
import json
from collections import defaultdict
from datetime import date
from html import escape
from pathlib import Path

from acesso import BASE
from autoria import mapear, vinculos
from coleta_escopo import require
from conferir_votacoes import conferir
from mandatos import secao_mandatos
from plenario import sessoes_html, votacoes_html
from presencas import ler
from territorio import CONTATO, LOCAL

ESTILO = """body{font:1rem/1.55 system-ui;color:#172e39;background:#f7f8f4;margin:0}
main,nav{max-width:74rem;margin:auto;padding:1.4rem}header{background:#123e42}
nav{display:flex;flex-wrap:wrap;gap:1rem}nav a{color:white}h1,h2{line-height:1.15}
a{color:#005b67}table{border-collapse:collapse}td,th,details{padding:.6rem;border-bottom:1px solid #ccd5d1}
summary{cursor:pointer}input{font:inherit;padding:.55rem;width:min(90%,32rem)}section{overflow-x:auto}"""
BUSCA = """<label>Buscar nesta página <input type="search" id="busca"></label>
<p role="status" id="status"></p><script defer src="busca.js"></script>"""
JS = """const campo = document.getElementById('busca');
const itens = [...document.querySelectorAll('[data-item]')];
const normal = s => s.toLocaleLowerCase('pt-BR').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');
const textos = itens.map(i => normal(i.textContent));
function filtrar(){const termos=normal(campo.value).trim().split(/\\s+/);let n=0;
itens.forEach((item,i)=>{item.hidden=!termos.every(t=>textos[i].includes(t));if(!item.hidden)n++});
document.getElementById('status').textContent=n+' registros encontrados';}
campo.addEventListener('input',filtrar);filtrar();"""


def carregar(nome):
    return json.loads(Path(nome + ".json").read_text())


def materia(mid):
    require(type(mid) is int and mid > 0, "ID de matéria inválido")
    return f'<a href="{BASE}/materia/{mid}">Matéria {mid}</a>'


def montar():
    resumo = carregar("validacao-producao")
    rel_votos = carregar("conferencia-votacoes")
    autoria = carregar("autoria")
    territorio = carregar("territorio")
    cobertura = carregar("cobertura")
    escopo = carregar("scope-report")
    pessoas = {p["id"]: p["nome_parlamentar"] for p in ler("parlamentares")["rows"]}
    mapa = mapear(ler("tipos_autor")["rows"], ler("autores")["rows"], pessoas)
    require(set(resumo) == set(autoria) == set(rel_votos) == {"2025","2026"}, "Anos divergentes")
    paginas = {}
    documentos = {}
    for ano in sorted(resumo):
        materias = ler("materias_" + ano)["rows"]
        resultados = ler("resultados_" + ano)["rows"]
        votos = ler("votos_" + ano)["rows"]
        require(resumo[ano] == dict(materias=len(materias), resultados=len(resultados), votos=len(votos))
                and rel_votos[ano] == conferir(resultados, votos) and not rel_votos[ano]["divergencias"]
                and vinculos(materias, mapa) == autoria[ano], "Produção ou autoria divergente")
        linhas = []
        for m,a in zip(materias, autoria[ano]):
            mid = m["id"]
            require(mid not in documentos, "Matéria repetida entre anos")
            documentos[mid] = date.fromisoformat(m["data_apresentacao"]).isoformat()
            nomes = [escape(pessoas[i]) for i in a["parlamentares"]]
            if a["outros_autores"]:
                nomes.append(f'Outros autores cadastrados: {a["outros_autores"]}')
            linhas.append(f'<li data-item>{materia(mid)} · nº {m["numero"]}/{ano} · {documentos[mid]} · '
                          + (", ".join(nomes) or "Autoria não informada") + '</li>')
        paginas[f'Matérias {ano}'] = BUSCA + "<ul>" + "".join(linhas) + "</ul>"
        paginas[f'Votações {ano}'] = BUSCA + votacoes_html(resultados, votos, pessoas).replace("<details>","<details data-item>")
    paginas["Sessões"] = BUSCA + sessoes_html(cobertura, carregar("ocorrencias"), pessoas).replace("<details>","<details data-item>")
    locais = defaultdict(list)
    vistos = set()
    for d in territorio["documentos"]:
        mid = d["id"]
        require(mid not in vistos and documentos[mid] == d["data"], "Índice territorial divergente")
        vistos.add(mid)
        for local in d["locais"]:
            require(LOCAL.fullmatch(local) and not CONTATO.search(local), "Rótulo territorial inválido")
            locais[local].append(mid)
    require(vistos == documentos.keys(), "Índice territorial incompleto")
    linhas = [f'<details data-item><summary>{escape(local)} · {len(ids)} matérias</summary>'
              + ", ".join(materia(i) for i in ids) + "</details>" for local,ids in sorted(locais.items())]
    paginas["Ruas e bairros"] = ("<p>A busca cobre menções explícitas reconhecidas nas ementas. "
                                  "Uma busca vazia não comprova ausência de pedidos para o local.</p>"
                                  + BUSCA + "".join(linhas))
    grupos = []
    vistos = set()
    for grupo in territorio["ementas_iguais"]:
        require(len(grupo) > 1, "Grupo unitário")
        itens = []
        for d in grupo:
            mid = d["id"]
            require(mid not in vistos and documentos[mid] == d["data"], "Agrupamento divergente")
            vistos.add(mid)
            itens.append(materia(mid) + " · " + documentos[mid])
        grupos.append("<li data-item>" + " / ".join(itens) + "</li>")
    paginas["Pedidos repetidos"] = ("<p>Indicações e requerimentos agrupados por texto idêntico, "
        "ignorando maiúsculas e espaços. A repetição não comprova falta de atendimento.</p>" + BUSCA
        + "<ol>" + "".join(grupos) + "</ol>")
    paginas["Radar Cascavel"] = (f'<p>Produção legislativa de 2025 e 2026 consultada em novembro de 2026. '
        f'{len(documentos)} matérias. Presenças e ocorrências em {cobertura["elegiveis"]} sessões '
        f'até {escape(cobertura["data_de_corte"])}. A falta de registro não indica ausência.</p>'
        + secao_mandatos(Path("staging"), escopo))
    return paginas


def main():
    paginas = montar()
    nomes = {t: f"pagina-{i}.html" for i,t in enumerate(paginas)}
    nomes["Radar Cascavel"] = "index.html"
    nav = "".join(f'<a href="{nomes[t]}">{t}</a>' for t in ["Radar Cascavel", *list(paginas)[:-1]])
    pasta = Path("site-candidato")
    pasta.mkdir(exist_ok=False)
    (pasta / "busca.js").write_text(JS)
    for titulo, corpo in paginas.items():
        (pasta / nomes[titulo]).write_text(f'<!doctype html><html lang="pt-BR"><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{titulo} | Radar Cascavel</title>'
            f'<style>{ESTILO}</style><header><nav aria-label="Seções">{nav}</nav></header>'
            f'<main><h1>{titulo}</h1>{corpo}<footer><p>Fonte: Câmara Municipal de Cascavel, SAPL. '
            '<a href="https://github.com/fabriziomellernovo/Radar-Cascavel/issues/new">Solicitar correção</a>'
            '</p></footer></main></html>')


if __name__ == "__main__":
    main()
