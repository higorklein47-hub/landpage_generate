"""Gera um site de teste forçando os 4 pilotos novos:
- sobre_011
- diferenciais_012
- servicos_013
- cta_intermediario_012

Saída em saida/teste_pilotos/index.html
"""
import os
import random

import gerador
from gerador import gerar_paleta, fabricar_site


FORCAR = {
    "sobre": "sobre_011.html",
    "diferenciais": "diferenciais_012.html",
    "servicos": "servicos_013.html",
    "cta_intermediario": "cta_intermediario_012.html",
}


def main():
    original_sortear = gerador.sortear_variacao

    def sortear_patched(pasta, rng=None, atmosfera=None, peso_afinidade=3, nicho=None):
        base = os.path.basename(pasta.rstrip("\\/"))
        if base in FORCAR:
            caminho = os.path.join(pasta, FORCAR[base])
            if os.path.exists(caminho):
                return gerador.ler_arquivo(caminho), FORCAR[base]
        return original_sortear(pasta, rng=rng, atmosfera=atmosfera,
                                 peso_afinidade=peso_afinidade, nicho=nicho)

    gerador.sortear_variacao = sortear_patched

    dados = {
        "nome_empresa": "Vinci Construtora",
        "segmento": "Construção e Reformas",
        "descricao": "Construtora especializada em obras residenciais e comerciais com mais de uma década de mercado. Acompanhamento direto dos sócios e execução com equipe própria.",
        "nicho": "default",
        "endereco": "Av. Brigadeiro Faria Lima, 2500, Itaim Bibi, São Paulo, SP",
        "cidade_estado": "São Paulo · SP",
        "cep": "01451-001",
        "telefone": "(11) 3045-7700",
        "whatsapp": "5511991234567",
        "horario_semana": "Segunda a sexta · 8h às 18h",
        "horario_sabado": "Sábado · com agendamento",
    }

    paleta = gerar_paleta(dados["nome_empresa"], modo="auto")
    dados.update(paleta)

    rng = random.Random(7)
    html, receita = fabricar_site(dados, rng=rng)

    pasta_saida = os.path.join("saida", "teste_pilotos")
    os.makedirs(pasta_saida, exist_ok=True)
    caminho = os.path.join(pasta_saida, "index.html")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"[Receita]")
    for k, v in receita.items():
        print(f"  {k:<22}: {v}")
    print(f"[Sucesso] {caminho}")

    gerador.sortear_variacao = original_sortear


if __name__ == "__main__":
    main()
