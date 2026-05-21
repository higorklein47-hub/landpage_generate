"""Sistema de substituição de imagens hard-coded por fotos reais do Unsplash,
contextualizadas pelo nicho do site. Acoplamento mínimo com gerador.py:
expõe uma única função pública `substituir_imagens(html, nicho, rng)`.

Princípio: NUNCA quebra a geração. Sem chave, sem internet, com API caída
ou rate-limitada, o HTML original é devolvido intacto.
"""
import os
import re
import json
import time
import urllib.request
import urllib.parse
import urllib.error


# =====================================================================
# 1. CARREGAMENTO DE CONFIGURAÇÃO
# =====================================================================
def _carregar_env():
    """Parser minimalista de .env — sem dependência de python-dotenv.
    Lê pares CHAVE=valor, ignora comentários e linhas vazias, não sobrescreve
    variáveis já definidas no ambiente."""
    caminho = ".env"
    if not os.path.exists(caminho):
        return
    with open(caminho, "r", encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, valor = linha.split("=", 1)
            chave = chave.strip()
            valor = valor.strip().strip('"').strip("'")
            os.environ.setdefault(chave, valor)


_carregar_env()


# =====================================================================
# 2. CACHE EM DISCO (sobrevive entre execuções)
# =====================================================================
CACHE_DIR = ".cache"
CACHE_FILE = os.path.join(CACHE_DIR, "imagens.json")
CACHE_TTL_SEG = 7 * 24 * 3600  # 7 dias


def _cache_carregar():
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _cache_salvar(cache):
    os.makedirs(CACHE_DIR, exist_ok=True)
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except OSError:
        pass  # cache é otimização, não pode quebrar a geração


def _cache_vivo(entrada):
    return entrada and (time.time() - entrada.get("ts", 0)) < CACHE_TTL_SEG


# =====================================================================
# 3. CLIENTE UNSPLASH
# =====================================================================
_API_BASE = "https://api.unsplash.com/search/photos"
_TIMEOUT = 5  # segundos

# Estado global de execução — limita chamadas após rate limit / falha de chave
_unsplash_desligado = False
_motivo_desligamento = None


def _desligar(motivo):
    """Marca o módulo como inativo pelo restante da execução. Próximas calls
    retornarão o HTML original sem sequer tentar a API."""
    global _unsplash_desligado, _motivo_desligamento
    if not _unsplash_desligado:
        print(f"[imagens] desligado: {motivo}")
    _unsplash_desligado = True
    _motivo_desligamento = motivo


def _buscar_unsplash(query, chave):
    """Chama a API e devolve lista de URLs (até 30). Em qualquer falha,
    devolve [] e — em casos terminais (401/403/429) — desliga o módulo."""
    url = f"{_API_BASE}?{urllib.parse.urlencode({'query': query, 'per_page': 30, 'orientation': 'landscape'})}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Client-ID {chave}",
        "Accept-Version": "v1",
    })
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        # Extrai URL "regular" (~1080px) — boa pra hero, OK pra cards
        urls = [r["urls"]["regular"] for r in data.get("results", []) if "urls" in r]
        return urls
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            _desligar(f"chave inválida (HTTP {e.code})")
        elif e.code == 429:
            _desligar("rate limit atingido (HTTP 429)")
        else:
            print(f"[imagens] HTTP {e.code} em '{query}' — pulando")
        return []
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[imagens] erro de rede em '{query}': {e} — pulando")
        return []


def _obter_pool(query, cache, chave):
    """Devolve lista de URLs pra uma query, usando cache se disponível e
    fresco. Atualiza o cache em caso de busca nova."""
    entrada = cache.get(query)
    if _cache_vivo(entrada):
        return entrada["urls"]
    if _unsplash_desligado:
        # Sem API e sem cache: retorna o que tiver, mesmo expirado
        return entrada["urls"] if entrada else []
    urls = _buscar_unsplash(query, chave)
    if urls:
        cache[query] = {"ts": time.time(), "urls": urls}
    elif entrada:
        # Falhou agora mas tem cache antigo? Usa o antigo.
        return entrada["urls"]
    return urls


# =====================================================================
# 4. CATÁLOGO DE QUERIES POR NICHO
# =====================================================================
def _carregar_queries():
    caminho = os.path.join("nichos", "queries_imagem.json")
    if not os.path.exists(caminho):
        return {"default": {}}
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        print(f"[imagens] erro carregando queries: {e}")
        return {"default": {}}


def _queries_para(catalogo, nicho, tipo):
    """Resolve a lista de queries pro par (nicho, tipo) com fallback em cascata:
    nicho/tipo → default/tipo → default/decorativo → [tipo cru como query]."""
    perfil = catalogo.get(nicho) or catalogo.get("default") or {}
    if tipo in perfil and perfil[tipo]:
        return perfil[tipo]
    fb = catalogo.get("default", {})
    if tipo in fb and fb[tipo]:
        return fb[tipo]
    if "decorativo" in fb and fb["decorativo"]:
        return fb["decorativo"]
    return [tipo]


# =====================================================================
# 5. CLASSIFICADOR DE CONTEXTO
# =====================================================================
# Regex pra achar <img> que aponta pro CDN Unsplash. Captura o src completo.
_IMG_UNSPLASH_RE = re.compile(
    r'<img\b[^>]*?\bsrc\s*=\s*["\'](https?://images\.unsplash\.com/[^"\']+)["\'][^>]*>',
    re.IGNORECASE
)

# Regex pra achar URLs Unsplash dentro de `background: url(...)` ou `background-image: url(...)`
# em style inline (style="...") ou em <style>...</style>. Captura só a URL.
# Aceita aspas simples, duplas ou nenhuma dentro do url().
_BG_UNSPLASH_RE = re.compile(
    r"""url\(\s*["']?(https?://images\.unsplash\.com/[^"')\s]+)["']?\s*\)""",
    re.IGNORECASE
)

# Regex pra detectar em qual seção uma posição do HTML está, usando os
# marcadores <!-- secao:NOME --> ... <!-- /secao:NOME --> inseridos pelo gerador.
_SECAO_ABRE_RE = re.compile(r"<!--\s*secao:([\w_]+)\s*-->", re.IGNORECASE)
_SECAO_FECHA_RE = re.compile(r"<!--\s*/secao:([\w_]+)\s*-->", re.IGNORECASE)


def _secao_em(html, pos):
    """Descobre qual marcador <!-- secao:X --> contém a posição `pos`.
    Varredura linear da esquerda pra direita mantendo pilha. Não cacheamos
    porque a função `substituir_imagens` é chamada uma vez por site."""
    pilha = []
    for m in re.finditer(r"<!--\s*/?secao:([\w_]+)\s*-->", html[:pos], re.IGNORECASE):
        if m.group(0).startswith("<!-- /") or m.group(0).startswith("<!--/"):
            if pilha:
                pilha.pop()
        else:
            pilha.append(m.group(1))
    return pilha[-1] if pilha else None


# Mapa: padrão de classe (subtring) → tipo. Avaliado em ordem; primeiro hit ganha.
_PADROES_CLASSE = [
    # Retratos / pessoas
    (("foto-pessoa", "retrato", "barbeiro", "chef", "doutor", "doctor", "perfil-time", "time-foto", "team-photo"), "retrato"),
    (("tm00", "team", "membro"), "retrato"),
    # Imóveis (compartilha tipo "produto" mas catálogo Unsplash trata via query do nicho imobiliaria)
    (("imovel", "imob", "id00"), "produto"),
    # Produtos
    (("produto", "pd00", "card-produto", "prod-foto"), "produto"),
    # Antes/depois
    (("antes", "before", "ad-antes"), "antes"),
    (("depois", "after", "ad-depois"), "depois"),
    # Galeria
    (("galeria", "gallery", "gal00", "g00"), "galeria"),
]


def _classificar(html, match):
    """Decide o tipo da imagem (hero/produto/retrato/galeria/antes/depois/decorativo)
    olhando: (1) qual seção a contém, (2) class/id do <img> e dos ~300 chars
    antes dele."""
    pos = match.start()
    secao = _secao_em(html, pos)

    # Tipos óbvios pela seção
    if secao in ("topo", "midia"):
        return "hero"
    if secao == "antes_depois":
        # Dentro de antes/depois, distingue pela ordem do par no HTML local
        ctx = html[max(0, pos - 400):pos + 200].lower()
        # Heurística simples: se aparecer "antes" mais perto antes do img, é antes
        i_antes = ctx.rfind("antes")
        i_depois = ctx.rfind("depois")
        if i_antes > i_depois:
            return "antes"
        if i_depois > i_antes:
            return "depois"
        return "galeria"
    if secao == "galeria":
        return "galeria"
    if secao == "time":
        return "retrato"

    # Caso geral: olha classes nos ~400 chars antes do <img>
    ctx = html[max(0, pos - 400):pos + len(match.group(0))].lower()
    for substrings, tipo in _PADROES_CLASSE:
        if any(s in ctx for s in substrings):
            return tipo

    # Fallback por seção
    if secao in ("produtos_destaque",):
        return "produto"
    if secao in ("imoveis_destaque",):
        return "produto"
    return "decorativo"


# =====================================================================
# 6. ORQUESTRADOR
# =====================================================================
def _substituir_url_no_match(match, nova_url):
    """Reconstrói a tag <img> preservando todos os outros atributos, trocando
    apenas o valor de src."""
    tag = match.group(0)
    src_antigo = match.group(1)
    return tag.replace(src_antigo, nova_url, 1)


def substituir_imagens(html, nicho, rng):
    """Função pública. Recebe o HTML completo do site, devolve HTML com URLs
    Unsplash trocadas por fotos coerentes com o nicho.

    Falha graciosa: se não houver chave, API estiver caída, ou catálogo
    vazio, devolve o HTML original sem erro.
    """
    chave = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    if not chave:
        print("[imagens] UNSPLASH_ACCESS_KEY não definida — usando URLs originais")
        return html

    catalogo = _carregar_queries()
    cache = _cache_carregar()
    cache_modificado = False

    # Memoiza URL final por (tipo, índice no pool) pra evitar repetição na mesma página
    usadas = set()

    def _escolher_url(tipo):
        nonlocal cache_modificado
        queries = _queries_para(catalogo, nicho, tipo)
        # Junta pools de todas as queries do tipo num só (mais variedade)
        pool = []
        for q in queries:
            urls = _obter_pool(q, cache, chave)
            if cache.get(q, {}).get("ts", 0) > time.time() - 5:
                cache_modificado = True
            pool.extend(urls)
        # Remove duplicatas mantendo ordem
        vistos = set()
        pool_unico = []
        for u in pool:
            if u not in vistos:
                vistos.add(u)
                pool_unico.append(u)
        if not pool_unico:
            return None
        # Tenta evitar reusar URLs já colocadas nesta página
        disponiveis = [u for u in pool_unico if u not in usadas] or pool_unico
        escolhida = rng.choice(disponiveis)
        usadas.add(escolhida)
        return escolhida

    # Faz substituições — coletamos matches de <img> e de background: url(...)
    # numa única lista ordenada por posição. Cada item: (kind, match).
    matches_img = [("img", m) for m in _IMG_UNSPLASH_RE.finditer(html)]
    matches_bg = [("bg", m) for m in _BG_UNSPLASH_RE.finditer(html)]
    # Evita dupla-substituição: se um <img> e um bg-url cobrem o mesmo range, mantém só o img.
    img_ranges = [(m.start(), m.end()) for _, m in matches_img]
    matches_bg = [
        (k, m) for k, m in matches_bg
        if not any(start <= m.start() < end for start, end in img_ranges)
    ]
    matches = sorted(matches_img + matches_bg, key=lambda km: km[1].start())
    if not matches:
        return html

    pedacos = []
    cursor = 0
    trocadas = 0
    for kind, m in matches:
        tipo = _classificar(html, m)
        nova_url = _escolher_url(tipo)
        pedacos.append(html[cursor:m.start()])
        if nova_url:
            if kind == "img":
                pedacos.append(_substituir_url_no_match(m, nova_url))
            else:  # bg
                # Substitui apenas a URL dentro do url(...) preservando aspas/parênteses
                url_antiga = m.group(1)
                pedacos.append(m.group(0).replace(url_antiga, nova_url, 1))
            trocadas += 1
        else:
            pedacos.append(m.group(0))
        cursor = m.end()
    pedacos.append(html[cursor:])

    if cache_modificado:
        _cache_salvar(cache)

    print(f"[imagens] {trocadas}/{len(matches)} URLs substituídas (nicho: {nicho})")
    return "".join(pedacos)
