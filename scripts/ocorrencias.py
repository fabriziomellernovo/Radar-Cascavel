"""Confere as ocorrências por sessão. Só guarda IDs e indicação de conteúdo."""
import json
from html.parser import HTMLParser
from pathlib import Path

from acesso import BASE
from coleta_escopo import collect, require
from presencas import ler

ENDPOINT = "sessao/ocorrenciasessao"


class TextoVisivel(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tem_texto = False
        self.oculto = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"style", "script"}:
            self.oculto += 1

    def handle_endtag(self, tag):
        if tag in {"style", "script"} and self.oculto:
            self.oculto -= 1

    def handle_data(self, texto):
        if not self.oculto and texto.replace("\u200b", "").strip():
            self.tem_texto = True


def classificar(linhas, sessoes):
    por_sessao = {}
    for linha in linhas:
        sid = linha["sessao_plenaria"]
        require(sid not in por_sessao, f"Mais de um registro de ocorrências na sessão {sid}")
        por_sessao[sid] = linha
    saida = []
    for sid in sorted(sessoes):
        registro = por_sessao.get(sid)
        situacao = "sem_registro_no_sapl"
        if registro is not None:
            situacao = "com_texto" if registro["tem_texto"] else "registro_sem_texto"
        saida.append({"sessao": sid, "situacao": situacao, "fonte": f"{BASE}/sessao/{sid}/resumo"})
    return saida


def main():
    cobertura = json.loads(Path("cobertura.json").read_text())
    require(cobertura["cobertura_integral_de_consulta"] is True and cobertura["pendentes"] == 0,
            "Base de sessões pendente")
    sessoes = {s["id"] for s in cobertura["sessoes"] if s["situacao"] in {"com_lista", "sem_registro_no_sapl"}}
    require(len(sessoes) == cobertura["elegiveis"] and sessoes
            and sessoes <= {s["id"] for s in ler("sessoes")["rows"]}, "Escopo de sessões divergente")

    def projetar(linha):
        parser = TextoVisivel()
        require(type(linha["sessao_plenaria"]) is int and isinstance(linha["conteudo"], str),
                "Formato de ocorrência inesperado")
        parser.feed(linha["conteudo"])
        parser.close()
        linha["tem_texto"] = parser.tem_texto
        return True

    # O endpoint completo evita concluir que uma sessão está vazia por um filtro ignorado.
    linhas = collect("ocorrencias_indice", ENDPOINT, {}, projetar,
                     ["id", "sessao_plenaria", "tem_texto"], allow_empty=True, distinct="sessao_plenaria")
    registros = classificar(linhas, sessoes)
    relatorio = {"data_de_corte_das_sessoes": cobertura["data_de_corte"],
                 "execucao_base": cobertura["execucao_base"], "sessoes_consultadas": len(registros),
                 "fonte": f"{BASE}/api/{ENDPOINT}/", "sessoes": registros}
    Path("ocorrencias.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
