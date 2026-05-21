import os
import re
import json
import random
import hashlib
import colorsys
import urllib.parse

from imagens import substituir_imagens


# =====================================================================
# 1. PALETA PROCEDURAL
# =====================================================================
def _hsl_to_hex(h, s, l):
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))


def gerar_paleta(seed_str, modo="auto"):
    """Gera paleta consistente a partir de uma seed (nome da empresa).
    Mesma seed = mesma paleta. Seeds diferentes = paletas diferentes."""
    seed_int = int(hashlib.md5(seed_str.encode("utf-8")).hexdigest(), 16)
    rng = random.Random(seed_int)

    matiz_primaria = rng.random()
    deslocamento = rng.choice([0.08, 0.12, -0.08, -0.12, 0.45, 0.55])
    matiz_secundaria = (matiz_primaria + deslocamento) % 1.0

    if modo == "auto":
        modo = rng.choice(["dark", "dark", "light"])

    if modo == "dark":
        return {
            "cor_primaria": _hsl_to_hex(matiz_primaria, 0.85, 0.55),
            "cor_secundaria": _hsl_to_hex(matiz_secundaria, 0.80, 0.55),
            "cor_fundo": _hsl_to_hex(matiz_primaria, 0.25, 0.07),
            "cor_texto": "#f8fafc",
            "cor_card": _hsl_to_hex(matiz_primaria, 0.22, 0.12),
        }
    return {
        "cor_primaria": _hsl_to_hex(matiz_primaria, 0.75, 0.48),
        "cor_secundaria": _hsl_to_hex(matiz_secundaria, 0.70, 0.55),
        "cor_fundo": "#f8fafc",
        "cor_texto": "#0b0f19",
        "cor_card": "#ffffff",
    }


# =====================================================================
# 2. LOADER DE ARQUIVOS
# =====================================================================
def ler_arquivo(caminho):
    with open(caminho, "r", encoding="utf-8") as f:
        return f.read()


_AFINIDADE_RE = re.compile(r"<!--\s*afinidade:\s*([^>]+?)\s*-->", re.IGNORECASE)
_NICHO_RE = re.compile(r"<!--\s*nicho:\s*([^>]+?)\s*-->", re.IGNORECASE)
_NICHO_EXC_RE = re.compile(r"<!--\s*nicho-excluir:\s*([^>]+?)\s*-->", re.IGNORECASE)


def _split_csv(s):
    return {t.strip().lower() for t in s.split(",") if t.strip()}


def ler_afinidades(conteudo):
    """Extrai a lista de atmosferas afins declaradas no topo do arquivo via
    `<!-- afinidade: brutalism, wired_press -->`. Retorna set de slugs sem .css."""
    m = _AFINIDADE_RE.search(conteudo[:500])
    if not m:
        return set()
    return {t.replace(".css", "") for t in _split_csv(m.group(1))}


def ler_nicho_tags(conteudo):
    """Lê tags de nicho do topo do arquivo. Retorna (incluir, excluir):
    - `<!-- nicho: academia, escola -->` => whitelist (incluir = {'academia','escola'})
    - `<!-- nicho-excluir: barbearia -->` => blacklist (excluir = {'barbearia'})
    Arquivo sem tags = universal (incluir=set(), excluir=set())."""
    cabeca = conteudo[:500]
    inc = _split_csv(_NICHO_RE.search(cabeca).group(1)) if _NICHO_RE.search(cabeca) else set()
    exc = _split_csv(_NICHO_EXC_RE.search(cabeca).group(1)) if _NICHO_EXC_RE.search(cabeca) else set()
    return inc, exc


def _arquivo_compativel(cabeca, nicho_slug):
    """True se o arquivo pode ser usado para esse nicho."""
    if not nicho_slug:
        return True
    inc, exc = ler_nicho_tags(cabeca)
    if nicho_slug in exc:
        return False
    if inc and nicho_slug not in inc:
        return False
    return True


def sortear_variacao(pasta, rng=None, atmosfera=None, peso_afinidade=3, nicho=None):
    """Sorteia um arquivo .html da pasta indicada e retorna seu conteúdo.

    - `atmosfera`: aplica peso `peso_afinidade` em arquivos com `<!-- afinidade: X -->`.
    - `nicho`: filtra arquivos via `<!-- nicho: X -->` (whitelist) e
      `<!-- nicho-excluir: Y -->` (blacklist). Arquivos sem tag são universais.

    Se o filtro de nicho remover todos os candidatos, devolve a lista completa
    como fallback — melhor um site com seção genérica do que erro."""
    arquivos = [f for f in os.listdir(pasta) if f.endswith(".html")]
    if not arquivos:
        raise FileNotFoundError(f"Nenhum .html encontrado em {pasta}")
    r = rng or random
    # Pré-lê cabeçalhos uma vez
    cabecas = {f: open(os.path.join(pasta, f), "r", encoding="utf-8").read(500) for f in arquivos}
    # Filtra por nicho
    if nicho:
        candidatos = [f for f in arquivos if _arquivo_compativel(cabecas[f], nicho.lower())]
        if not candidatos:
            candidatos = arquivos  # fallback
    else:
        candidatos = arquivos
    # Aplica peso de afinidade
    if atmosfera:
        atm_slug = atmosfera.lower().replace(".css", "")
        pesos = [peso_afinidade if atm_slug in ler_afinidades(cabecas[f]) else 1 for f in candidatos]
        escolhido = r.choices(candidatos, weights=pesos, k=1)[0]
    else:
        escolhido = r.choice(candidatos)
    return ler_arquivo(os.path.join(pasta, escolhido)), escolhido


# =====================================================================
# 2.5 PERFIS DE NICHO
# =====================================================================
def carregar_nicho(nome):
    """Carrega o perfil de nicho do disco. Fallback para 'default' se ausente."""
    caminho = os.path.join("nichos", f"{nome}.json")
    if not os.path.exists(caminho):
        caminho = os.path.join("nichos", "default.json")
    with open(caminho, "r", encoding="utf-8") as f:
        return json.load(f)


def detectar_nicho(segmento, nicho_explicito=None):
    """Detecção híbrida: prioriza `nicho_explicito`, senão tenta inferir do
    `segmento` cruzando com `detectar` dos perfis. Quando vários nichos batem,
    vence o que tem a keyword MAIS LONGA (mais específica), evitando que
    "estética automotiva" caia em "estética" do barbearia ou que "escola
    infantil" caia em "escola" da academia."""
    if nicho_explicito:
        return nicho_explicito.lower()
    if not segmento:
        return "default"
    seg_lower = segmento.lower()
    melhor_nicho = "default"
    melhor_score = 0  # comprimento da keyword que bateu
    for nome in os.listdir("nichos"):
        if not nome.endswith(".json") or nome == "default.json":
            continue
        try:
            with open(os.path.join("nichos", nome), "r", encoding="utf-8") as f:
                perfil = json.load(f)
            for kw in perfil.get("detectar", []):
                kw_lower = kw.lower()
                if kw_lower in seg_lower and len(kw_lower) > melhor_score:
                    melhor_score = len(kw_lower)
                    melhor_nicho = perfil["nome"]
        except (json.JSONDecodeError, OSError):
            continue
    return melhor_nicho


def gerar_conteudo_dinamico(dados, perfil, rng):
    """Sintetiza placeholders dinâmicos no `dados` baseado no perfil + seed.
    Não sobrescreve valores já presentes em `dados` — permite override manual.

    Gera: stats numéricos, planos de mensalidade, dados de time, pratos do
    cardápio, casos antes/depois — tudo coerente com o nicho."""
    conteudo = perfil.get("conteudo", {})

    # Stats simples (numero por range ou de uma lista de valores)
    for stat in conteudo.get("stats", []):
        chave = stat["chave"]
        if chave in dados:
            continue
        if "valores" in stat:
            dados[chave] = rng.choice(stat["valores"])
        else:
            dados[chave] = rng.randint(stat["min"], stat["max"])

    # Planos (academia / saas)
    planos = conteudo.get("planos")
    if planos:
        p = rng.choice(planos)
        dados.setdefault("plano_basico_preco", p["basico"])
        dados.setdefault("plano_intermediario_preco", p["intermediario"])
        dados.setdefault("plano_avancado_preco", p["avancado"])
        dados.setdefault("plano_intermediario_economia", p["economia"])

    # Cardápio (restaurante)
    pratos_pools = conteudo.get("pratos")
    if pratos_pools:
        pratos = rng.choice(pratos_pools)
        for i, prato in enumerate(pratos[:6], start=1):
            dados.setdefault(f"prato_{i}_nome", prato["nome"])
            dados.setdefault(f"prato_{i}_desc", prato["desc"])
            dados.setdefault(f"prato_{i}_preco", prato["preco"])

    # Time (barbearia / academia)
    time = conteudo.get("time")
    if time:
        # Embaralha cópia
        ordem = list(time)
        rng.shuffle(ordem)
        for i, membro in enumerate(ordem[:4], start=1):
            dados.setdefault(f"time_{i}_nome", membro["nome"])
            dados.setdefault(f"time_{i}_nome_curto", membro["nome"].split()[0])
            dados.setdefault(f"time_{i}_papel", membro["papel"])
            dados.setdefault(f"time_{i}_anos", membro.get("anos", 5))
            dados.setdefault(f"time_{i}_clientes", rng.randint(180, 1400))
            dados.setdefault(f"time_{i}_bio", membro.get("bio", ""))
            for j, esp in enumerate(membro.get("esp", [])[:3], start=1):
                dados.setdefault(f"time_{i}_esp_{j}", esp)

    # Depoimentos (todos os nichos)
    depoimentos_pool = conteudo.get("depoimentos")
    if depoimentos_pool:
        ordem = list(depoimentos_pool)
        rng.shuffle(ordem)
        for i, d in enumerate(ordem[:6], start=1):
            dados.setdefault(f"depoimento_{i}_nome", d["nome"])
            dados.setdefault(f"depoimento_{i}_inicial", d["nome"][0].upper())
            dados.setdefault(f"depoimento_{i}_cargo", d.get("cargo", "Cliente"))
            dados.setdefault(f"depoimento_{i}_texto", d["texto"])
            dados.setdefault(f"depoimento_{i}_tempo", d.get("tempo", "recentemente"))
            dados.setdefault(f"depoimento_{i}_nota", d.get("nota", "5"))

    # Antes/Depois (estética auto)
    casos = conteudo.get("antes_depois")
    if casos:
        # Embaralha
        ordem = list(casos)
        rng.shuffle(ordem)
        for i, c in enumerate(ordem[:3], start=1):
            dados.setdefault(f"ad_{i}_titulo", c["titulo"])
            dados.setdefault(f"ad_{i}_desc", c["desc"])
            dados.setdefault(f"ad_{i}_tempo", c["tempo"])
            dados.setdefault(f"ad_{i}_horas", c["horas"])
            dados.setdefault(f"ad_{i}_etapas", c["etapas"])
        if ordem:
            dest = ordem[0]
            dados.setdefault("ad_destaque_titulo", dest["titulo"])
            dados.setdefault("ad_destaque_desc", dest["desc"])
            dados.setdefault("ad_destaque_tempo", dest["tempo"])
            dados.setdefault("ad_destaque_valor", dest.get("valor", "Sob consulta"))

    # Áreas de atuação (advocacia / contabilidade)
    areas_pools = conteudo.get("areas")
    if areas_pools:
        areas = rng.choice(areas_pools)
        for i, a in enumerate(areas[:6], start=1):
            dados.setdefault(f"area_{i}_nome", a["nome"])
            dados.setdefault(f"area_{i}_desc", a["desc"])

    # Imóveis em destaque (imobiliária)
    imov_pools = conteudo.get("imoveis")
    if imov_pools:
        ordem = list(rng.choice(imov_pools))
        rng.shuffle(ordem)
        for i, im in enumerate(ordem[:6], start=1):
            dados.setdefault(f"imovel_{i}_titulo", im["titulo"])
            dados.setdefault(f"imovel_{i}_tipo", im["tipo"])
            dados.setdefault(f"imovel_{i}_preco", im["preco"])
            dados.setdefault(f"imovel_{i}_area", im["area"])
            dados.setdefault(f"imovel_{i}_quartos", im["quartos"])
            dados.setdefault(f"imovel_{i}_vagas", im["vagas"])
            for j, d in enumerate(im.get("destaques", [])[:3], start=1):
                dados.setdefault(f"imovel_{i}_dest_{j}", d)

    # Agenda de cultos (igreja)
    cultos_pools = conteudo.get("cultos")
    if cultos_pools:
        cultos = rng.choice(cultos_pools)
        for i, c in enumerate(cultos[:5], start=1):
            dados.setdefault(f"culto_{i}_dia", c["dia"])
            dados.setdefault(f"culto_{i}_horario", c["horario"])
            dados.setdefault(f"culto_{i}_titulo", c["titulo"])
            dados.setdefault(f"culto_{i}_desc", c["desc"])

    # Doações (igreja / ong) — sintetiza nomes/desc por destaque
    doacoes_pools = conteudo.get("doacoes")
    if doacoes_pools:
        doacoes = rng.choice(doacoes_pools)
        for i, d in enumerate(doacoes[:4], start=1):
            dados.setdefault(f"doacao_{i}_tipo", d["tipo"])
            dados.setdefault(f"doacao_{i}_desc", d["desc"])

    # Causas (ong)
    causas_pools = conteudo.get("causas")
    if causas_pools:
        causas = rng.choice(causas_pools)
        for i, c in enumerate(causas[:6], start=1):
            dados.setdefault(f"causa_{i}_titulo", c["titulo"])
            dados.setdefault(f"causa_{i}_desc", c["desc"])
            dados.setdefault(f"causa_{i}_meta", c["meta"])

    # Pacotes de evento (eventos)
    pacotes_pools = conteudo.get("pacotes")
    if pacotes_pools:
        pacotes = rng.choice(pacotes_pools)
        for i, p in enumerate(pacotes[:3], start=1):
            dados.setdefault(f"pacote_{i}_nome", p["nome"])
            dados.setdefault(f"pacote_{i}_convidados", p["convidados"])
            dados.setdefault(f"pacote_{i}_preco_por", p["preco_por"].replace("R$ ", "").strip())
            for j, item in enumerate(p.get("inclui", [])[:8], start=1):
                dados.setdefault(f"pacote_{i}_inclui_{j}", item)

    # Categorias (ecommerce / moda / floricultura)
    categorias_pools = conteudo.get("categorias")
    if categorias_pools:
        categorias = rng.choice(categorias_pools)
        for i, c in enumerate(categorias[:6], start=1):
            dados.setdefault(f"categoria_{i}_nome", c["nome"])
            dados.setdefault(f"categoria_{i}_qtd", c["qtd"])
            dados.setdefault(f"categoria_{i}_icone", c["icone"])

    # Convênios aceitos (família saúde)
    convenios_pools = conteudo.get("convenios")
    if convenios_pools:
        convenios = rng.choice(convenios_pools)
        for i, c in enumerate(convenios[:8], start=1):
            dados.setdefault(f"convenio_{i}_nome", c["nome"])
            dados.setdefault(f"convenio_{i}_planos", c.get("planos", "Todos os planos"))

    # Especialidades (família saúde — clinica, odontologia, fisio, etc)
    especialidades_pools = conteudo.get("especialidades")
    if especialidades_pools:
        especialidades = rng.choice(especialidades_pools)
        for i, e in enumerate(especialidades[:6], start=1):
            dados.setdefault(f"especialidade_{i}_titulo", e["titulo"])
            dados.setdefault(f"especialidade_{i}_desc", e["desc"])
            dados.setdefault(f"especialidade_{i}_icone", e.get("icone", "✚"))

    # Produtos em destaque (ecommerce / moda / pet_shop / floricultura)
    produtos_pools = conteudo.get("produtos")
    if produtos_pools:
        ordem = list(rng.choice(produtos_pools))
        rng.shuffle(ordem)
        for i, p in enumerate(ordem[:6], start=1):
            dados.setdefault(f"produto_{i}_nome", p["nome"])
            dados.setdefault(f"produto_{i}_categoria", p["categoria"])
            dados.setdefault(f"produto_{i}_preco_de", p["preco_de"])
            dados.setdefault(f"produto_{i}_preco", p["preco"])
            dados.setdefault(f"produto_{i}_desconto", p["desconto"])
            dados.setdefault(f"produto_{i}_tag", p["tag"])

    return dados


def gerar_textos_secoes(dados, perfil, perfil_default):
    """Aplica textos de seção (prosa hard-coded variabilizada) ao `dados`.

    Lê o bloco `textos` do perfil do nicho, com fallback ao mesmo bloco em
    `default`. Cada chave em `textos[<secao>]` vira `<secao>_<chave>`. Sub-dicts
    aninhados (cards/etapas com índices) viram `<secao>_<n>_<slot>`.

    Bloco especial `variacoes`: chaves específicas por arquivo de variação,
    achatadas como `<secao>_<variacao>_<slot>` — usado quando o layout
    fugir do padrão canônico (timeline, accordion, tabela comparativa).

    Não sobrescreve valores já em `dados` (setdefault) — permite override manual."""

    def _aplicar(secao, bloco):
        for chave, valor in bloco.items():
            if chave == "variacoes" and isinstance(valor, dict):
                for var_id, var_bloco in valor.items():
                    if isinstance(var_bloco, dict):
                        for slot, val in var_bloco.items():
                            dados.setdefault(f"{secao}_{var_id}_{slot}", val)
                continue
            if isinstance(valor, dict):
                # Sub-bloco numerado tipo "1": {"tag": "...", "titulo": "..."}
                for slot, val in valor.items():
                    dados.setdefault(f"{secao}_{chave}_{slot}", val)
            else:
                dados.setdefault(f"{secao}_{chave}", valor)

    nicho_textos = perfil.get("textos", {})
    default_textos = perfil_default.get("textos", {})

    # Aplica nicho primeiro (vence pelo setdefault); default preenche o restante
    for secao, bloco in nicho_textos.items():
        if isinstance(bloco, dict):
            _aplicar(secao, bloco)
    for secao, bloco in default_textos.items():
        if isinstance(bloco, dict):
            _aplicar(secao, bloco)

    return dados


def sortear_estilo(rng=None):
    """Sorteia uma atmosfera CSS global da pasta estilos/."""
    arquivos = [f for f in os.listdir("estilos") if f.endswith(".css")]
    escolhido = (rng or random).choice(arquivos)
    return ler_arquivo(os.path.join("estilos", escolhido)), escolhido


# =====================================================================
# 3. COMPILADOR
# =====================================================================
def preparar_dados_contato(dados):
    """Deriva campos de localização e contato a partir do endereço informado.
    Auto-gera endereco_maps (URL-encoded para iframe do Google Maps),
    whatsapp_link e telefone_link a partir dos campos brutos."""
    endereco = dados.get("endereco", "")
    if endereco and "endereco_maps" not in dados:
        dados["endereco_maps"] = urllib.parse.quote(endereco)

    whatsapp = dados.get("whatsapp", "")
    if whatsapp and "whatsapp_link" not in dados:
        # remove tudo que não for dígito para o link wa.me
        digitos = "".join(c for c in whatsapp if c.isdigit())
        dados["whatsapp_link"] = f"https://wa.me/{digitos}"

    telefone = dados.get("telefone", "")
    if telefone and "telefone_link" not in dados:
        digitos = "".join(c for c in telefone if c.isdigit())
        dados["telefone_link"] = f"tel:+{digitos}" if not digitos.startswith("0") else f"tel:{digitos}"

    return dados


def fabricar_site(dados, rng=None):
    """Monta o HTML final compondo seções na ordem definida pelo perfil de nicho.

    O nicho é determinado por:
    1. `dados['nicho']` explícito (ex: 'academia')
    2. Inferência por palavras-chave no `dados['segmento']`
    3. Fallback 'default' (comportamento equivalente ao antigo)

    Cada nicho declara em `nichos/<nome>.json`:
    - `fluxo`: ordem das seções a usar
    - `excluir`: pastas que esse nicho nunca usa
    - `conteudo`: placeholders dinâmicos sintetizados via seed determinística"""

    dados = preparar_dados_contato(dict(dados))

    # Detecta e carrega perfil de nicho
    nicho_slug = detectar_nicho(dados.get("segmento"), dados.get("nicho"))
    perfil = carregar_nicho(nicho_slug)

    # Sorteia atmosfera (CSS)
    css, css_nome = sortear_estilo(rng)
    tag_css = f"<style>{css}</style>"
    atm = css_nome.replace(".css", "")

    # Gera conteúdo dinâmico (planos, time, pratos, antes/depois...)
    # Usa rng dedicado pra ser determinístico se seed presente
    rng_conteudo = random.Random(rng.random() if rng else None) if rng else random.Random()
    dados = gerar_conteudo_dinamico(dados, perfil, rng_conteudo)

    # Fallback ao default para pools genéricos (ex: depoimentos) que o nicho
    # não definiu. setdefault no gerador garante que dados do nicho ganham.
    perfil_default = carregar_nicho("default")
    dados = gerar_conteudo_dinamico(dados, perfil_default, rng_conteudo)

    # Textos de seção: prosa que era hard-coded nos HTMLs, agora vem do JSON
    # do nicho com fallback ao default. Roda DEPOIS do conteudo_dinamico pra
    # permitir que keys específicas do nicho (ex: stats_anos) sobrescrevam.
    dados = gerar_textos_secoes(dados, perfil, perfil_default)

    # Compõe seções na ordem definida pelo fluxo do perfil
    fluxo = perfil.get("fluxo", ["menu", "topo", "sobre", "diferenciais", "servicos", "footer"])
    excluir = set(perfil.get("excluir", []))
    receita = {"css": css_nome, "nicho": nicho_slug}
    blocos = []
    topo_html = None
    for secao in fluxo:
        if secao in excluir:
            continue
        pasta = os.path.join("secoes", secao)
        if not os.path.isdir(pasta):
            continue
        html_bloco, nome = sortear_variacao(pasta, rng, atmosfera=atm, nicho=nicho_slug)
        receita[secao] = nome
        # Envolve em marcadores de seção pra o módulo de imagens
        # inferir contexto (topo→hero, time→retrato, galeria→galeria, etc).
        bloco_marcado = f"<!-- secao:{secao} -->\n{html_bloco}\n<!-- /secao:{secao} -->"
        if secao == "topo":
            topo_html = bloco_marcado
            # marcador para substituir depois da mídia
            blocos.append("__TOPO_PLACEHOLDER__")
        else:
            blocos.append(bloco_marcado)

    # Mídia é embutida no topo via placeholder
    if topo_html:
        midia, midia_nome = sortear_variacao("secoes/midia", rng, atmosfera=atm, nicho=nicho_slug)
        topo_html = topo_html.replace("{{ ELEMENTO_MIDIA }}", midia)
        receita["midia"] = midia_nome
        blocos = [topo_html if b == "__TOPO_PLACEHOLDER__" else b for b in blocos]

    conteudo = "\n".join(blocos)

    html = ler_arquivo("templates/base.html")
    html = html.replace("{{ ESTILO_VISUAL_DINAMICO }}", tag_css)
    html = html.replace("{{ conteudo_do_site }}", conteudo)

    for chave, valor in dados.items():
        html = html.replace(f"{{{{ {chave} }}}}", str(valor))

    # Pós-processa: troca URLs Unsplash hard-coded por fotos coerentes com o nicho.
    # Falha gracioso se sem chave/API: devolve HTML original.
    html = substituir_imagens(html, nicho_slug, rng or random)

    return html, receita


# =====================================================================
# 4. EXECUÇÃO
# =====================================================================
if __name__ == "__main__":
    dados_da_empresa = {
        "nome_empresa": "Higor",
        "segmento": "Esquadrias de Alumínio e Fachadas de Vidro",
        "descricao": "Projetamos estruturas elegantes e altamente resistentes para residências e prédios comerciais. Especialistas em vidros temperados, fachadas pele de vidro e portões sob medida com durabilidade incomparável.",
        # === CONTATO E LOCALIZAÇÃO ===
        "endereco": "Av. Paulista, 1578, Bela Vista, São Paulo, SP",
        "cidade_estado": "São Paulo · SP",
        "cep": "01310-200",
        "telefone": "(11) 4000-0000",
        "whatsapp": "5511900000000",
        "horario_semana": "Segunda a sexta · 8h às 18h",
        "horario_sabado": "Sábado · 8h às 12h",
    }

    paleta = gerar_paleta(dados_da_empresa["nome_empresa"], modo="auto")
    dados_da_empresa.update(paleta)
    print(f"[Paleta] primaria={paleta['cor_primaria']} secundaria={paleta['cor_secundaria']} fundo={paleta['cor_fundo']}")

    site_html, receita = fabricar_site(dados_da_empresa)

    slug = "".join(c.lower() if c.isalnum() else "-" for c in dados_da_empresa["nome_empresa"]).strip("-")
    pasta_saida = os.path.join("saida", slug)
    os.makedirs(pasta_saida, exist_ok=True)
    caminho_final = os.path.join(pasta_saida, "index.html")
    with open(caminho_final, "w", encoding="utf-8") as f:
        f.write(site_html)

    print(f"[Receita] {receita}")
    print(f"[Sucesso] Arquivo gerado em: {caminho_final}")
