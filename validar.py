"""Validador estatico de placeholders.

Checa, sem rodar gerador.py, se todo `{{ slot }}` que aparece em
`secoes/**/*.html` e `templates/**/*.html` tem origem garantida:
chave em `nichos/<nicho>.json` (achatada pela mesma regra de
`gerar_textos_secoes`), em `gerar_conteudo_dinamico`, em dados do
__main__, ou marcador especial do compilador.

Rodar:
    python validar.py            # valida todos os nichos
    python validar.py academia   # valida so um nicho

Saida: lista de placeholders orfaos por nicho + sumario. Exit 1 se houver orfaos.
"""
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).parent
DIR_NICHOS = RAIZ / "nichos"
DIR_SECOES = RAIZ / "secoes"
DIR_TEMPLATES = RAIZ / "templates"

# Regex do placeholder. Aceita {{ nome }} com espacos opcionais. Captura o nome.
RE_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

# Marcadores especiais do compilador (gerador.py).
# ELEMENTO_MIDIA: substituido em fabricar_site antes do render geral.
# ESTILO_VISUAL_DINAMICO e conteudo_do_site: substituidos no template base.
MARCADORES_COMPILADOR = {
    "ELEMENTO_MIDIA",
    "ESTILO_VISUAL_DINAMICO",
    "conteudo_do_site",
}

# Chaves do dict `dados_da_empresa` no __main__ e o que `preparar_dados_contato` deriva.
CHAVES_DADOS_BASE = {
    "nome_empresa", "segmento", "descricao",
    "endereco", "cidade_estado", "cep",
    "telefone", "whatsapp",
    "horario_semana", "horario_sabado",
    "endereco_maps", "whatsapp_link", "telefone_link",
    "nicho",
    # cores vem de gerar_paleta
    "cor_primaria", "cor_secundaria", "cor_fundo",
    "cor_texto", "cor_card", "cor_borda",
}


def achatar_textos(textos):
    """Mesma logica de `gerar_textos_secoes._aplicar` em gerador.py.

    Recebe o bloco `textos` de um perfil de nicho e devolve o conjunto
    de chaves que ele expoe (achatadas pra `secao_chave`, `secao_N_slot`,
    `secao_var_id_slot`)."""
    chaves = set()
    for secao, bloco in textos.items():
        if not isinstance(bloco, dict):
            continue
        for chave, valor in bloco.items():
            if chave == "variacoes" and isinstance(valor, dict):
                for var_id, var_bloco in valor.items():
                    if isinstance(var_bloco, dict):
                        for slot in var_bloco.keys():
                            chaves.add(f"{secao}_{var_id}_{slot}")
                continue
            if isinstance(valor, dict):
                for slot in valor.keys():
                    chaves.add(f"{secao}_{chave}_{slot}")
            else:
                chaves.add(f"{secao}_{chave}")
    return chaves


def chaves_de_conteudo_dinamico(conteudo):
    """Replica `gerar_conteudo_dinamico` pra saber que chaves ele criaria.
    Considera o pior caso (todos os pools com max de itens)."""
    chaves = set()

    for stat in conteudo.get("stats", []):
        chaves.add(stat["chave"])

    if conteudo.get("planos"):
        chaves.update({
            "plano_basico_preco", "plano_intermediario_preco",
            "plano_avancado_preco", "plano_intermediario_economia",
        })

    if conteudo.get("pratos"):
        for i in range(1, 7):
            chaves.update({f"prato_{i}_nome", f"prato_{i}_desc", f"prato_{i}_preco"})

    if conteudo.get("time"):
        for i in range(1, 5):
            chaves.update({
                f"time_{i}_nome", f"time_{i}_nome_curto", f"time_{i}_papel",
                f"time_{i}_anos", f"time_{i}_clientes", f"time_{i}_bio",
            })
            for j in range(1, 4):
                chaves.add(f"time_{i}_esp_{j}")

    if conteudo.get("depoimentos"):
        for i in range(1, 7):
            chaves.update({
                f"depoimento_{i}_nome", f"depoimento_{i}_inicial",
                f"depoimento_{i}_cargo", f"depoimento_{i}_texto",
                f"depoimento_{i}_tempo", f"depoimento_{i}_nota",
            })

    if conteudo.get("antes_depois"):
        for i in range(1, 4):
            chaves.update({
                f"ad_{i}_titulo", f"ad_{i}_desc",
                f"ad_{i}_tempo", f"ad_{i}_horas", f"ad_{i}_etapas",
            })
        chaves.update({
            "ad_destaque_titulo", "ad_destaque_desc",
            "ad_destaque_tempo", "ad_destaque_valor",
        })

    if conteudo.get("areas"):
        for i in range(1, 7):
            chaves.update({f"area_{i}_nome", f"area_{i}_desc"})

    if conteudo.get("imoveis"):
        for i in range(1, 7):
            chaves.update({
                f"imovel_{i}_titulo", f"imovel_{i}_tipo", f"imovel_{i}_preco",
                f"imovel_{i}_area", f"imovel_{i}_quartos", f"imovel_{i}_vagas",
            })
            for j in range(1, 4):
                chaves.add(f"imovel_{i}_dest_{j}")

    if conteudo.get("cultos"):
        for i in range(1, 6):
            chaves.update({
                f"culto_{i}_dia", f"culto_{i}_horario",
                f"culto_{i}_titulo", f"culto_{i}_desc",
            })

    if conteudo.get("doacoes"):
        for i in range(1, 5):
            chaves.update({f"doacao_{i}_tipo", f"doacao_{i}_desc"})

    if conteudo.get("causas"):
        for i in range(1, 7):
            chaves.update({f"causa_{i}_titulo", f"causa_{i}_desc", f"causa_{i}_meta"})

    if conteudo.get("pacotes"):
        for i in range(1, 4):
            chaves.update({
                f"pacote_{i}_nome", f"pacote_{i}_convidados", f"pacote_{i}_preco_por",
            })
            for j in range(1, 9):
                chaves.add(f"pacote_{i}_inclui_{j}")

    if conteudo.get("categorias"):
        for i in range(1, 7):
            chaves.update({
                f"categoria_{i}_nome", f"categoria_{i}_qtd", f"categoria_{i}_icone",
            })

    if conteudo.get("convenios"):
        for i in range(1, 9):
            chaves.update({f"convenio_{i}_nome", f"convenio_{i}_planos"})

    if conteudo.get("especialidades"):
        for i in range(1, 7):
            chaves.update({
                f"especialidade_{i}_titulo",
                f"especialidade_{i}_desc",
                f"especialidade_{i}_icone",
            })

    if conteudo.get("produtos"):
        for i in range(1, 7):
            chaves.update({
                f"produto_{i}_nome", f"produto_{i}_categoria",
                f"produto_{i}_preco_de", f"produto_{i}_preco",
                f"produto_{i}_desconto", f"produto_{i}_tag",
            })

    return chaves


def carregar_perfil(nicho):
    """Carrega `nichos/<nicho>.json`. Retorna {} se nao existir."""
    arquivo = DIR_NICHOS / f"{nicho}.json"
    if not arquivo.exists():
        return {}
    with open(arquivo, encoding="utf-8") as f:
        return json.load(f)


def chaves_disponiveis(nicho_slug):
    """Conjunto de placeholders garantidos em runtime para `nicho_slug`.

    Une: dados base + marcadores compilador + textos achatados do nicho +
    textos achatados do default (fallback) + conteudo dinamico do nicho.
    """
    perfil = carregar_perfil(nicho_slug)
    perfil_default = carregar_perfil("default")

    chaves = set()
    chaves |= CHAVES_DADOS_BASE
    chaves |= MARCADORES_COMPILADOR
    chaves |= achatar_textos(perfil.get("textos", {}))
    chaves |= achatar_textos(perfil_default.get("textos", {}))
    chaves |= chaves_de_conteudo_dinamico(perfil.get("conteudo", {}))
    chaves |= chaves_de_conteudo_dinamico(perfil_default.get("conteudo", {}))

    return chaves


def coletar_placeholders_arquivo(caminho):
    """Devolve set de nomes de placeholders no arquivo."""
    try:
        with open(caminho, encoding="utf-8") as f:
            conteudo = f.read()
    except UnicodeDecodeError:
        # tenta cp1252 como fallback (raro, mas ja vimos)
        with open(caminho, encoding="cp1252") as f:
            conteudo = f.read()
    return set(RE_PLACEHOLDER.findall(conteudo))


def coletar_placeholders_pasta(pasta):
    """Mapa {caminho_relativo: set(placeholders)} pra todos os .html da pasta."""
    resultado = {}
    if not pasta.exists():
        return resultado
    for arq in sorted(pasta.glob("*.html")):
        resultado[str(arq.relative_to(RAIZ))] = coletar_placeholders_arquivo(arq)
    return resultado


def listar_nichos():
    """Slugs de nichos (exclui default e queries_imagem)."""
    nichos = []
    for arq in sorted(DIR_NICHOS.glob("*.json")):
        slug = arq.stem
        if slug in ("default", "queries_imagem"):
            continue
        nichos.append(slug)
    return nichos


def validar_nicho(nicho_slug):
    """Checa cada secao do fluxo do nicho contra as chaves disponiveis.

    Retorna lista de (secao, arquivo, placeholders_orfaos)."""
    perfil = carregar_perfil(nicho_slug)
    perfil_default = carregar_perfil("default")

    fluxo = perfil.get("fluxo") or perfil_default.get("fluxo", [])
    excluir = set(perfil.get("excluir", []))
    disponiveis = chaves_disponiveis(nicho_slug)

    problemas = []
    secoes_do_fluxo = [s for s in fluxo if s not in excluir]
    # midia eh embutida no topo via __TOPO_PLACEHOLDER__; sempre carrega
    if "midia" not in secoes_do_fluxo:
        secoes_do_fluxo.append("midia")

    for secao in secoes_do_fluxo:
        pasta = DIR_SECOES / secao
        if not pasta.is_dir():
            continue
        for arq_rel, slots in coletar_placeholders_pasta(pasta).items():
            orfaos = sorted(slots - disponiveis)
            if orfaos:
                problemas.append((secao, arq_rel, orfaos))

    return problemas


def validar_templates_base():
    """O template base/ usa marcadores especiais. Cheque so se ha algum inesperado."""
    problemas = []
    base = DIR_TEMPLATES
    if not base.exists():
        return problemas
    # No template base, alem dos marcadores especiais, qualquer placeholder
    # tem que vir de CHAVES_DADOS_BASE (porque o nicho ainda nao foi detectado
    # quando ele renderiza). Conservador: aceita CHAVES_DADOS_BASE | MARCADORES.
    aceitos = CHAVES_DADOS_BASE | MARCADORES_COMPILADOR
    for arq_rel, slots in coletar_placeholders_pasta(base).items():
        orfaos = sorted(slots - aceitos)
        if orfaos:
            problemas.append(("templates", arq_rel, orfaos))
    return problemas


def main():
    args = sys.argv[1:]
    if args:
        nichos = args
    else:
        nichos = listar_nichos()

    total_problemas = 0
    total_arquivos_quebrados = 0

    print(f"Validando {len(nichos)} nicho(s)...\n")

    # Template base primeiro
    base_problemas = validar_templates_base()
    if base_problemas:
        print("=== templates/ ===")
        for secao, arq, orfaos in base_problemas:
            print(f"  [{arq}] orfaos: {orfaos}")
            total_problemas += len(orfaos)
            total_arquivos_quebrados += 1
        print()

    for nicho in nichos:
        problemas = validar_nicho(nicho)
        if not problemas:
            print(f"[OK] {nicho}")
            continue
        print(f"[FALHA] {nicho} ({len(problemas)} arquivo(s) com orfaos)")
        for secao, arq, orfaos in problemas:
            print(f"  {arq}")
            for slot in orfaos:
                print(f"    - {slot}")
        total_problemas += sum(len(o) for _, _, o in problemas)
        total_arquivos_quebrados += len(problemas)
        print()

    print("=" * 60)
    print(f"Total: {total_arquivos_quebrados} arquivo(s) quebrado(s), "
          f"{total_problemas} placeholder(s) orfao(s).")

    return 0 if total_problemas == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
