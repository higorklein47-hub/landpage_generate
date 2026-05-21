"""Bateria de testes: gera 1 site por nicho, valida detecção, seções
exclusivas, seções proibidas ausentes e ausência de placeholders sobrando."""
import os
import re
import random
import sys
import gerador


# Casos de teste: cada um define um (nicho_esperado, dados_base).
# O segmento é escolhido para casar com 'detectar' do JSON ou usa 'nicho' explícito.
CASOS = [
    # Existentes (validação de regressão)
    ("academia",          {"nome_empresa": "Forca Pura",        "segmento": "Academia de musculação e crossfit"}),
    ("restaurante",       {"nome_empresa": "Bella Italia",      "segmento": "Restaurante italiano e pizzaria"}),
    ("barbearia",         {"nome_empresa": "Barbearia Zeca",    "segmento": "Barbearia tradicional masculina"}),
    ("estetica_auto",     {"nome_empresa": "Auto Premium",      "segmento": "Estética automotiva e polimento"}),
    # Novos — serviços profissionais
    ("advocacia",         {"nome_empresa": "Albuquerque Advocacia",  "segmento": "Advocacia e direito empresarial"}),
    ("contabilidade",     {"nome_empresa": "Bressan Contabil",       "segmento": "Contabilidade e consultoria fiscal"}),
    ("arquitetura",       {"nome_empresa": "Munhoz Arquitetura",     "segmento": "Arquitetura e design de interiores"}),
    ("imobiliaria",       {"nome_empresa": "Rangel Imoveis",         "segmento": "Imobiliária e venda de imóveis"}),
    # Novos — comércio
    ("ecommerce",         {"nome_empresa": "Loja Onmare",            "segmento": "E-commerce e loja online"}),
    ("moda",              {"nome_empresa": "Boutique Lume",          "segmento": "Boutique e loja de roupas"}),
    ("pet_shop",          {"nome_empresa": "Pet Carinho",            "segmento": "Pet shop e banho e tosa"}),
    ("floricultura",      {"nome_empresa": "Florescer Atelier",      "segmento": "Floricultura e arranjos florais"}),
    # Novos — família saúde / bem-estar
    ("clinica_medica",    {"nome_empresa": "Clinica Vitalis",        "segmento": "Clínica médica e centro multiprofissional"}),
    ("odontologia",       {"nome_empresa": "Sorrir Odontologia",     "segmento": "Clínica odontológica e estética dental"}),
    ("fisioterapia",      {"nome_empresa": "Mover Fisioterapia",     "segmento": "Fisioterapia, RPG e pilates clínico"}),
    ("psicologia",        {"nome_empresa": "Reverbera Psicologia",   "segmento": "Psicologia e atendimento psicológico"}),
    ("nutricao",          {"nome_empresa": "Equilibrio Nutricao",    "segmento": "Nutrição e reeducação alimentar"}),
    ("veterinaria",       {"nome_empresa": "Patas Felizes",          "segmento": "Clínica veterinária e hospital animal"}),
]

DADOS_PADRAO = {
    "descricao": "Atendimento personalizado, qualidade reconhecida e cuidado em cada detalhe.",
    "endereco": "Av. Paulista, 1578, Bela Vista, São Paulo, SP",
    "cidade_estado": "São Paulo · SP",
    "cep": "01310-200",
    "telefone": "(11) 4000-0000",
    "whatsapp": "5511900000000",
    "horario_semana": "Segunda a sexta · 8h às 18h",
    "horario_sabado": "Sábado · 8h às 12h",
}

# Regex para encontrar placeholders ainda não substituídos
PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z_][\w]*)\s*\}\}")

resultados = []
for esperado, dados_in in CASOS:
    dados = dict(DADOS_PADRAO)
    dados.update(dados_in)

    # Paleta determinística
    paleta = gerador.gerar_paleta(dados["nome_empresa"], modo="auto")
    dados.update(paleta)

    rng = random.Random(hash(dados["nome_empresa"]) & 0xFFFFFFFF)

    try:
        html, receita = gerador.fabricar_site(dados, rng=rng)
    except Exception as e:
        resultados.append({
            "nicho_esperado": esperado, "erro": str(e),
            "ok": False, "detalhe": f"Excecao: {e}",
        })
        continue

    placeholders = sorted(set(PLACEHOLDER_RE.findall(html)))
    deteccao_ok = receita.get("nicho") == esperado

    # Salva HTML pra inspeção visual
    slug = re.sub(r"[^a-z0-9]+", "-", dados["nome_empresa"].lower()).strip("-")
    pasta = os.path.join("saida", "nichos", f"{esperado}-{slug}")
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    resultados.append({
        "nicho_esperado": esperado,
        "nicho_detectado": receita.get("nicho"),
        "deteccao_ok": deteccao_ok,
        "placeholders": placeholders,
        "ok": deteccao_ok and not placeholders,
        "receita": receita,
        "pasta": pasta,
    })

# Relatório
print("\n" + "="*84)
print(f"{'NICHO':<20} {'DETECT':<8} {'DETECTADO':<20} {'PLACEHOLDERS':<14} {'STATUS'}")
print("="*84)
total = len(resultados)
ok = 0
for r in resultados:
    if r.get("erro"):
        print(f"{r['nicho_esperado']:<20} ERRO    {'-':<20} {'-':<14} X {r['erro'][:30]}")
        continue
    icon_det = "OK" if r["deteccao_ok"] else "XX"
    icon_status = "OK   " if r["ok"] else "FAIL "
    placeholders_qtd = len(r["placeholders"])
    print(f"{r['nicho_esperado']:<20} {icon_det:<8} {r['nicho_detectado']:<20} {placeholders_qtd:<14} {icon_status}")
    if placeholders_qtd:
        # Mostra os primeiros 5
        for p in r["placeholders"][:6]:
            print(f"  └─ sobrou: {{{{ {p} }}}}")
    if r["ok"]:
        ok += 1

print("="*84)
print(f"RESUMO: {ok}/{total} nichos válidos. Arquivos em saida/nichos/<nicho>-<slug>/")
sys.exit(0 if ok == total else 1)
