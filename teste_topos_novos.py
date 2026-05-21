"""Gera um site para cada novo topo (012 a 016) com nichos diferentes,
forçando o topo escolhido via monkeypatch em sortear_variacao.

Saída em saida/teste_topo_012/, saida/teste_topo_013/, etc.
"""
import os
import random

import gerador
from gerador import gerar_paleta, fabricar_site


# Cenários — cada topo testado com um nicho diferente para variedade visual
CENARIOS = [
    {
        "topo": "topo_012.html",
        "slug": "teste_topo_012_fullbleed",
        "dados": {
            "nome_empresa": "Vortex Studios",
            "segmento": "Produtora Audiovisual",
            "descricao": "Estúdio premiado em produção de comerciais, videoclipes e conteúdo cinematográfico. Equipe sênior com mais de 12 anos no mercado.",
            "nicho": "midia",
            "endereco": "Rua Augusta, 1200, Consolação, São Paulo, SP",
            "cidade_estado": "São Paulo · SP",
            "cep": "01304-001",
            "telefone": "(11) 3201-7700",
            "whatsapp": "5511988887777",
            "horario_semana": "Segunda a sexta · 10h às 19h",
            "horario_sabado": "Sábado · sob demanda",
        },
    },
    {
        "topo": "topo_013.html",
        "slug": "teste_topo_013_split",
        "dados": {
            "nome_empresa": "Atelier Norte",
            "segmento": "Arquitetura de Interiores",
            "descricao": "Projetos residenciais e comerciais com identidade autoral, foco em materiais nobres e funcionalidade integrada à estética contemporânea.",
            "nicho": "arquitetura",
            "endereco": "Alameda Lorena, 1500, Jardins, São Paulo, SP",
            "cidade_estado": "São Paulo · SP",
            "cep": "01424-001",
            "telefone": "(11) 4002-8922",
            "whatsapp": "5511991122334",
            "horario_semana": "Segunda a sexta · 9h às 18h",
            "horario_sabado": "Sábado · com agendamento",
        },
    },
    {
        "topo": "topo_014.html",
        "slug": "teste_topo_014_glassmorphism",
        "dados": {
            "nome_empresa": "Lumière Estética",
            "segmento": "Clínica Estética Avançada",
            "descricao": "Tratamentos faciais e corporais com tecnologia de ponta. Equipe médica especializada em harmonização e procedimentos minimamente invasivos.",
            "nicho": "estetica",
            "endereco": "Rua Oscar Freire, 999, Jardins, São Paulo, SP",
            "cidade_estado": "São Paulo · SP",
            "cep": "01426-001",
            "telefone": "(11) 3061-2200",
            "whatsapp": "5511994455667",
            "horario_semana": "Terça a sábado · 10h às 20h",
            "horario_sabado": "Sábado · 10h às 18h",
        },
    },
    {
        "topo": "topo_015.html",
        "slug": "teste_topo_015_magazine",
        "dados": {
            "nome_empresa": "Vinícola São Joaquim",
            "segmento": "Vinhos Boutique",
            "descricao": "Vinhos finos produzidos em pequenas safras na Serra Catarinense, com uvas selecionadas a mão e processo artesanal de vinificação.",
            "nicho": "default",
            "endereco": "Rodovia SC-114, km 38, São Joaquim, SC",
            "cidade_estado": "São Joaquim · SC",
            "cep": "88600-000",
            "telefone": "(49) 3233-1900",
            "whatsapp": "5549988776655",
            "horario_semana": "Quarta a domingo · 11h às 18h",
            "horario_sabado": "Visita guiada · com reserva",
        },
    },
    {
        "topo": "topo_016.html",
        "slug": "teste_topo_016_saas_mesh",
        "dados": {
            "nome_empresa": "Forge Academia",
            "segmento": "Academia de Alta Performance",
            "descricao": "Treinos personalizados, equipamentos de última geração e acompanhamento individual. Para quem leva resultado a sério.",
            "nicho": "academia",
            "endereco": "Av. Faria Lima, 3500, Itaim Bibi, São Paulo, SP",
            "cidade_estado": "São Paulo · SP",
            "cep": "04538-132",
            "telefone": "(11) 3046-5566",
            "whatsapp": "5511995566778",
            "horario_semana": "Segunda a sexta · 5h às 23h",
            "horario_sabado": "Sábado e domingo · 8h às 18h",
        },
    },
]


def main():
    original_sortear = gerador.sortear_variacao

    for cenario in CENARIOS:
        topo_forcado = cenario["topo"]

        def sortear_patched(pasta, rng=None, atmosfera=None, peso_afinidade=3, nicho=None):
            # Se for a pasta do topo, força o arquivo deste cenário
            if pasta.endswith("topo") or pasta.endswith("topo\\") or pasta.endswith("topo/"):
                caminho = os.path.join(pasta, topo_forcado)
                if os.path.exists(caminho):
                    return gerador.ler_arquivo(caminho), topo_forcado
            return original_sortear(pasta, rng=rng, atmosfera=atmosfera,
                                     peso_afinidade=peso_afinidade, nicho=nicho)

        gerador.sortear_variacao = sortear_patched

        dados = dict(cenario["dados"])
        paleta = gerar_paleta(dados["nome_empresa"], modo="auto")
        dados.update(paleta)

        rng = random.Random(hash(cenario["slug"]) & 0xFFFFFFFF)
        html, receita = fabricar_site(dados, rng=rng)

        pasta_saida = os.path.join("saida", cenario["slug"])
        os.makedirs(pasta_saida, exist_ok=True)
        caminho = os.path.join(pasta_saida, "index.html")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"[OK] {cenario['slug']}")
        print(f"     topo  : {receita.get('topo')}")
        print(f"     midia : {receita.get('midia')}")
        print(f"     css   : {receita.get('css')}")
        print(f"     arq   : {caminho}")
        print()

    # Restaura função original
    gerador.sortear_variacao = original_sortear
    print("[Sucesso] 5 sites gerados em saida/teste_topo_*/")


if __name__ == "__main__":
    main()
