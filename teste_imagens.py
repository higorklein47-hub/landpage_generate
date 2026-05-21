"""Smoke test do módulo imagens.py.

Roda sem precisar do gerador completo:
- Verifica leitura do .env
- Chama a Unsplash API
- Confirma escrita do cache em disco
- Testa o classificador de contexto e a substituição de URL

Uso:  python teste_imagens.py
"""
import os
import random

import imagens


def teste_chave():
    chave = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    if chave:
        print(f"[OK] UNSPLASH_ACCESS_KEY carregada ({len(chave)} chars)")
        return True
    print("[FALHA] UNSPLASH_ACCESS_KEY ausente — crie .env com UNSPLASH_ACCESS_KEY=...")
    return False


def teste_busca():
    chave = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    if not chave:
        return False
    cache = imagens._cache_carregar()
    urls = imagens._obter_pool("barbershop interior", cache, chave)
    if not urls:
        print("[FALHA] Nenhuma URL retornada para 'barbershop interior'")
        return False
    print(f"[OK] {len(urls)} URLs obtidas para 'barbershop interior'")
    for u in urls[:3]:
        print(f"      {u[:80]}...")
    imagens._cache_salvar(cache)
    if os.path.exists(imagens.CACHE_FILE):
        print(f"[OK] Cache gravado em {imagens.CACHE_FILE}")
    return True


def teste_substituicao():
    """Verifica o pipeline completo: HTML com marcadores → URLs trocadas."""
    html_fake = """
    <!-- secao:topo -->
    <section><img src="https://images.unsplash.com/photo-1600585154340-be6161a56a0c?w=700" alt=""></section>
    <!-- /secao:topo -->
    <!-- secao:produtos_destaque -->
    <div class="pd001-foto"><img src="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400" alt=""></div>
    <!-- /secao:produtos_destaque -->
    <!-- secao:time -->
    <div class="tm001-foto"><img src="https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400" alt=""></div>
    <!-- /secao:time -->
    """
    rng = random.Random(42)
    resultado = imagens.substituir_imagens(html_fake, "barbearia", rng)
    if resultado == html_fake:
        print("[AVISO] HTML não foi modificado (provavelmente sem chave ou API offline)")
        return False
    if "images.unsplash.com" in resultado:
        print("[OK] Pipeline de substituição funcionou")
        return True
    print("[FALHA] Resultado não contém URLs Unsplash")
    return False


if __name__ == "__main__":
    print("=" * 60)
    print("SMOKE TEST — módulo imagens.py")
    print("=" * 60)
    ok1 = teste_chave()
    print()
    ok2 = teste_busca() if ok1 else False
    print()
    ok3 = teste_substituicao() if ok2 else False
    print()
    print("=" * 60)
    if ok1 and ok2 and ok3:
        print("RESULTADO: tudo OK — sistema de imagens pronto")
    else:
        print("RESULTADO: falhas — verifique mensagens acima")
    print("=" * 60)
