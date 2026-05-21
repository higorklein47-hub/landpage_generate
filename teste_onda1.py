"""Gera 4 sites de teste, cada um com uma combinação diferente das 16 novas variações
da Fase B (Onda 1). No total cobre todas as 16 variações novas.
"""
import os
import random

import gerador
from gerador import gerar_paleta, fabricar_site


# 4 cenários, cada um forçando 4 variações (1 de cada seção alvo)
# Cobre as 16 variações novas: sobre 012-015, diferenciais 013-016, servicos 014-017, cta 013-016
CENARIOS = [
    {
        "slug": "teste_onda1_a_timeline",
        "nome": "Construtora Vértice",
        "segmento": "Construção e Reformas",
        "descricao": "Construtora de pequeno e médio porte com atuação em obras residenciais e comerciais. Equipe própria, supervisão direta dos sócios e garantia formal por escrito.",
        "nicho": "default",
        "forcar": {"sobre": "sobre_012.html", "diferenciais": "diferenciais_013.html", "servicos": "servicos_014.html", "cta_intermediario": "cta_intermediario_013.html"},
    },
    {
        "slug": "teste_onda1_b_split",
        "nome": "Atelier Norte Arquitetura",
        "segmento": "Arquitetura de Interiores",
        "descricao": "Projetos residenciais e comerciais com identidade autoral, foco em materiais nobres e funcionalidade integrada à estética contemporânea.",
        "nicho": "arquitetura",
        "forcar": {"sobre": "sobre_013.html", "diferenciais": "diferenciais_014.html", "servicos": "servicos_015.html", "cta_intermediario": "cta_intermediario_014.html"},
    },
    {
        "slug": "teste_onda1_c_stack",
        "nome": "Lumière Estética",
        "segmento": "Clínica Estética Avançada",
        "descricao": "Tratamentos faciais e corporais com tecnologia de ponta. Equipe médica especializada em harmonização e procedimentos minimamente invasivos.",
        "nicho": "estetica",
        "forcar": {"sobre": "sobre_014.html", "diferenciais": "diferenciais_015.html", "servicos": "servicos_016.html", "cta_intermediario": "cta_intermediario_015.html"},
    },
    {
        "slug": "teste_onda1_d_magazine",
        "nome": "Studio Casa Boa",
        "segmento": "Reformas e Acabamentos",
        "descricao": "Especialistas em reformas residenciais e comerciais com foco em acabamentos premium. Atuamos com transparência e cronograma realista.",
        "nicho": "default",
        "forcar": {"sobre": "sobre_015.html", "diferenciais": "diferenciais_016.html", "servicos": "servicos_017.html", "cta_intermediario": "cta_intermediario_016.html"},
    },
]


def main():
    original = gerador.sortear_variacao

    for c in CENARIOS:
        forcar_map = c["forcar"]

        def sortear_patched(pasta, rng=None, atmosfera=None, peso_afinidade=3, nicho=None, _force=forcar_map):
            base = os.path.basename(pasta.rstrip("\\/"))
            if base in _force:
                caminho = os.path.join(pasta, _force[base])
                if os.path.exists(caminho):
                    return gerador.ler_arquivo(caminho), _force[base]
            return original(pasta, rng=rng, atmosfera=atmosfera, peso_afinidade=peso_afinidade, nicho=nicho)

        gerador.sortear_variacao = sortear_patched

        dados = {
            "nome_empresa": c["nome"],
            "segmento": c["segmento"],
            "descricao": c["descricao"],
            "nicho": c["nicho"],
            "endereco": "Rua Exemplo, 100, Centro, São Paulo, SP",
            "cidade_estado": "São Paulo · SP",
            "cep": "01000-000",
            "telefone": "(11) 3000-0000",
            "whatsapp": "5511999999999",
            "horario_semana": "Segunda a sexta · 9h às 18h",
            "horario_sabado": "Sábado · com agendamento",
        }
        dados.update(gerar_paleta(dados["nome_empresa"], modo="auto"))

        rng = random.Random(hash(c["slug"]) & 0xFFFFFFFF)
        html, receita = fabricar_site(dados, rng=rng)

        pasta_out = os.path.join("saida", c["slug"])
        os.makedirs(pasta_out, exist_ok=True)
        caminho = os.path.join(pasta_out, "index.html")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"[OK] {c['slug']}")
        for k in ("sobre", "diferenciais", "servicos", "cta_intermediario", "css"):
            print(f"     {k:<22}: {receita.get(k)}")
        print()

    gerador.sortear_variacao = original
    print("[Sucesso] 4 sites gerados em saida/teste_onda1_*/")


if __name__ == "__main__":
    main()
