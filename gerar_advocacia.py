"""Gera um site de exemplo de advocacia para inspecao visual da Fase 5a.

Roda gerador.fabricar_site com dados de um escritorio fictício.
Saida em saida/silva-coutinho-advogados/index.html.
"""
import os
import random

from gerador import gerar_paleta, fabricar_site


def main():
    dados = {
        "nome_empresa": "Silva Coutinho Advogados",
        "segmento": "Advocacia empresarial e tributária",
        "descricao": "Banca com mais de uma década de atuação em direito empresarial, tributário e do trabalho. Atendimento direto dos sócios em casos de alta complexidade.",
        "nicho": "advocacia",  # força o nicho sem precisar de inferência
        # contato
        "endereco": "Rua Boa Vista, 254, Centro, São Paulo, SP",
        "cidade_estado": "São Paulo · SP",
        "cep": "01014-001",
        "telefone": "(11) 3201-4400",
        "whatsapp": "5511987654321",
        "horario_semana": "Segunda a sexta · 9h às 18h",
        "horario_sabado": "Sábado · com agendamento",
    }

    paleta = gerar_paleta(dados["nome_empresa"], modo="auto")
    dados.update(paleta)
    print(f"[Paleta] primaria={paleta['cor_primaria']} "
          f"secundaria={paleta['cor_secundaria']} fundo={paleta['cor_fundo']}")

    # Seed determinística pra debug — sempre o mesmo sorteio
    rng = random.Random(42)

    html, receita = fabricar_site(dados, rng=rng)

    slug = "silva-coutinho-advogados"
    pasta = os.path.join("saida", slug)
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, "index.html")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"[Receita] {receita}")
    print(f"[Sucesso] {caminho}")


if __name__ == "__main__":
    main()
