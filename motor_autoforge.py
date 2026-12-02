import os
import json
import uuid
import datetime
import requests
from fpdf import FPDF
from google import genai

# Chaves de API Reais (Configuradas nos Secrets do GitHub)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GUMROAD_ACCESS_TOKEN = os.environ.get("GUMROAD_ACCESS_TOKEN", "").strip()
LEMONSQUEEZY_API_KEY = os.environ.get("LEMONSQUEEZY_API_KEY", "").strip()
KIWIFY_CLIENT_SECRET = os.environ.get("KIWIFY_CLIENT_SECRET", "").strip()
KIWIFY_ACCOUNT_ID = os.environ.get("KIWIFY_ACCOUNT_ID", "").strip()
PIX_KEY = os.environ.get("PIX_KEY", "47996447269")
MANUAL_QTY = os.environ.get("MANUAL_QTY", "").strip()

now_utc = datetime.datetime.now(datetime.timezone.utc)
now_brt = now_utc - datetime.timedelta(hours=3)

if MANUAL_QTY.isdigit():
    qtd = int(MANUAL_QTY)
    ciclo_nome = f"Execucao Manual ({now_brt.strftime('%H:%M')} BRT)"
elif now_utc.hour < 16:
    qtd = 3
    ciclo_nome = "Ciclo 09:00 AM (BRT)"
else:
    qtd = 2
    ciclo_nome = "Ciclo 18:00 PM (BRT)"

os.makedirs("produtos_gerados", exist_ok=True)
dados_file = "dados_painel.json"

if os.path.exists(dados_file):
    with open(dados_file, "r", encoding="utf-8") as f:
        painel = json.load(f)
else:
    painel = {
        "admin": "adevairn576@gmail.com",
        "pix_key": PIX_KEY,
        "ultima_atualizacao_brt": "",
        "integracoes": {},
        "produtos": []
    }

def limpar_texto_pdf(texto):
    return texto.encode("latin-1", "replace").decode("latin-1")

def gerar_pdf_bilingue(titulo, subtitulo, nicho, capitulos, filename, tag_idioma):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    # Capa
    pdf.add_page()
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_text_color(16, 185, 129)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 10, limpar_texto_pdf(f"{tag_idioma} | {nicho.upper()}"), ln=True, align="C")
    pdf.ln(28)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 22)
    pdf.multi_cell(0, 12, limpar_texto_pdf(titulo), align="C")
    pdf.ln(14)
    pdf.set_text_color(203, 213, 225)
    pdf.set_font("Helvetica", "", 13)
    pdf.multi_cell(0, 8, limpar_texto_pdf(subtitulo), align="C")
    
    for cap in capitulos:
        pdf.add_page()
        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "B", 15)
        pdf.multi_cell(0, 9, limpar_texto_pdf(cap["titulo"]))
        pdf.ln(4)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(0, 7, limpar_texto_pdf(cap["conteudo"]))
        
    pdf.output(filename)

def publicar_no_gumroad_real(titulo_en, copy_en, preco_usd):
    """
    Conecta na API oficial do Gumroad (EUA/Global):
    1. Valida o token e lista vendas reais em USD
    2. Tenta criar o produto diretamente na conta Gumroad via API
    """
    if not GUMROAD_ACCESS_TOKEN:
        return {"status": "Configure GUMROAD_ACCESS_TOKEN nos Secrets", "url": ""}
    try:
        # Consultar vendas reais em dolar
        sales_resp = requests.get(
            "https://api.gumroad.com/v2/sales",
            params={"access_token": GUMROAD_ACCESS_TOKEN},
            timeout=15
        )
        vendas_msg = ""
        if sales_resp.status_code == 200:
            sales_data = sales_resp.json().get("sales", [])
            vendas_msg = f" | Vendas USD registradas: {len(sales_data)}"

        # Criar produto na Gumroad API (price em centavos de dolar)
        price_cents = int(round(float(preco_usd) * 100))
        create_resp = requests.post(
            "https://api.gumroad.com/v2/products",
            data={
                "access_token": GUMROAD_ACCESS_TOKEN,
                "name": titulo_en,
                "description": copy_en,
                "price": price_cents
            },
            timeout=15
        )
        if create_resp.status_code in (200, 201) and create_resp.json().get("success"):
            prod_info = create_resp.json().get("product", {})
            short_url = prod_info.get("short_url", "")
            return {
                "status": f"Publicado automaticamente no Gumroad (USD){vendas_msg}",
                "url": short_url
            }
        return {
            "status": f"Conectado ao Gumroad (HTTP {create_resp.status_code}){vendas_msg}",
            "url": ""
        }
    except Exception as e:
        return {"status": f"Erro Gumroad: {str(e)}", "url": ""}

def consultar_lemonsqueezy_real():
    if not LEMONSQUEEZY_API_KEY:
        return "Configure LEMONSQUEEZY_API_KEY nos Secrets (Global USD/EUR)"
    try:
        headers = {
            "Accept": "application/vnd.api+json",
            "Content-Type": "application/vnd.api+json",
            "Authorization": f"Bearer {LEMONSQUEEZY_API_KEY}"
        }
        resp = requests.get("https://api.lemonsqueezy.com/v1/orders?page[size]=5", headers=headers, timeout=15)
        if resp.status_code == 200:
            total = resp.json().get("meta", {}).get("page", {}).get("total", 0)
            return f"Conectado (Pedidos globais USD/EUR: {total})"
        return f"Erro Lemon Squeezy: HTTP {resp.status_code}"
    except Exception as e:
        return f"Falha Lemon Squeezy: {str(e)}"

def consultar_kiwify_real():
    if not KIWIFY_CLIENT_SECRET or not KIWIFY_ACCOUNT_ID:
        return "Configure KIWIFY_CLIENT_SECRET e KIWIFY_ACCOUNT_ID nos Secrets"
    try:
        headers = {
            "Authorization": f"Bearer {KIWIFY_CLIENT_SECRET}",
            "x-kiwify-account-id": KIWIFY_ACCOUNT_ID,
            "Content-Type": "application/json"
        }
        resp = requests.get("https://public-api.kiwify.com/v1/sales?page_size=5", headers=headers, timeout=15)
        if resp.status_code == 200:
            total = resp.json().get("pagination", {}).get("count", 0)
            return f"Conectado (Vendas BR registradas: {total})"
        return f"Erro Kiwify: HTTP {resp.status_code}"
    except Exception as e:
        return f"Falha Kiwify: {str(e)}"

if not GEMINI_API_KEY:
    raise RuntimeError("ERRO: Configure o Secret GEMINI_API_KEY no GitHub antes de executar.")

client = genai.Client(api_key=GEMINI_API_KEY)
titulos_existentes = [p.get("titulo_pt", "") for p in painel["produtos"]]

prompt = f"""
Voce e um estrategista global de produtos digitais que vende tanto no Brasil (BRL) quanto nos EUA/Europa (USD - Gumroad, Lemon Squeezy, Etsy).
Crie exatamente {qtd} produtos digitais COMPLETOS e BILINGUES (Portugues + Ingles), diferentes destes ja criados: {titulos_existentes[-10:]}.
Foque em nichos de alta demanda internacional (AI Prompts for Business, Notion Productivity Systems, Micro-SaaS Playbooks, Personal Finance Trackers, Print-on-Demand Design Guides).

Retorne APENAS um JSON valido (sem markdown) no formato:
{{
  "produtos": [
    {{
      "nicho": "AI & Automation",
      "titulo_pt": "Titulo persuasivo em Portugues",
      "subtitulo_pt": "Subtitulo em Portugues",
      "preco_brl": 47.90,
      "copy_pt": "Texto de vendas em Portugues para Kiwify/Hotmart",
      "capitulos_pt": [
        {{"titulo": "Capitulo 1: ...", "conteudo": "Texto pratico e detalhado em portugues (minimo 160 palavras)..."}},
        {{"titulo": "Capitulo 2: ...", "conteudo": "Texto pratico e detalhado em portugues (minimo 160 palavras)..."}}
      ],
      "titulo_en": "High-Converting English Title for US/Global Market",
      "subtitulo_en": "Clear Actionable Subtitle in English",
      "preco_usd": 19.00,
      "copy_en": "Persuasive English sales page copy ready for Gumroad, Lemon Squeezy and Etsy",
      "capitulos_en": [
        {{"titulo": "Chapter 1: ...", "conteudo": "Detailed actionable English guide content (at least 160 words)..."}},
        {{"titulo": "Chapter 2: ...", "conteudo": "Step-by-step execution framework in English (at least 160 words)..."}}
      ]
    }}
  ]
}}
"""

response = client.models.generate_content(
    
    model="models/gemini-3.8-flash",
    contents=prompt,
)

raw_text = response.text.strip()
if raw_text.startswith("```"):
    raw_text = raw_text.split("```")[1]
    if raw_text.startswith("json"):
        raw_text = raw_text[4:]
raw_text = raw_text.strip()

resultado = json.loads(raw_text)
gumroad_ultimo_status = "Aguardando token Gumroad"

for item in resultado.get("produtos", []):
    prod_id = f"AF-{uuid.uuid4().hex[:6].upper()}"
    pdf_pt_path = f"produtos_gerados/{prod_id}-PT.pdf"
    pdf_en_path = f"produtos_gerados/{prod_id}-EN-USD.pdf"

    gerar_pdf_bilingue(
        item["titulo_pt"], item["subtitulo_pt"], item["nicho"],
        item["capitulos_pt"], pdf_pt_path, "EDICAO BRASIL (PT-BR)"
    )
    gerar_pdf_bilingue(
        item["titulo_en"], item["subtitulo_en"], item["nicho"],
        item["capitulos_en"], pdf_en_path, "GLOBAL EDITION (EN-US)"
    )

    gumroad_res = publicar_no_gumroad_real(item["titulo_en"], item["copy_en"], item["preco_usd"])
    gumroad_ultimo_status = gumroad_res["status"]

    registro = {
        "id": prod_id,
        "nicho": item["nicho"],
        "titulo_pt": item["titulo_pt"],
        "subtitulo_pt": item["subtitulo_pt"],
        "preco_brl": item["preco_brl"],
        "copy_pt": item["copy_pt"],
        "pdf_pt_url": pdf_pt_path,
        "titulo_en": item["titulo_en"],
        "subtitulo_en": item["subtitulo_en"],
        "preco_usd": item["preco_usd"],
        "copy_en": item["copy_en"],
        "pdf_en_url": pdf_en_path,
        "gumroad_url": gumroad_res["url"],
        "gumroad_status": gumroad_res["status"],
        "ciclo": ciclo_nome,
        "criado_em_brt": now_brt.strftime("%d/%m/%Y %H:%M")
    }
    painel["produtos"].insert(0, registro)

painel["ultima_atualizacao_brt"] = now_brt.strftime("%d/%m/%Y %H:%M:%S")
painel["integracoes"] = {
    "gumroad_global_usd": gumroad_ultimo_status,
    "lemonsqueezy_global_usd": consultar_lemonsqueezy_real(),
    "kiwify_brasil_brl": consultar_kiwify_real()
}

with open(dados_file, "w", encoding="utf-8") as f:
    json.dump(painel, f, ensure_ascii=False, indent=2)

print(f"Sucesso! {qtd} produtos bilingues (PT-BR + EN-USD) gerados e sincronizados.")
