import json
import os
import time
from datetime import datetime, timezone

try:
    from groq import Groq
except ImportError:
    raise ImportError(
        "Biblioteca 'groq' não encontrada.\n"
        "Execute: pip install groq python-dotenv"
    )

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

MODEL_CONFIG = {
    "provider": "Groq",
    "model_id": "openai/gpt-oss-120b",
    "model_description": "OpenAI GPT-OSS 120B (hospedado no Groq)",
    "temperature": 0.2,
    "max_tokens": 4000,
    "pausa_entre_requisitos": 10,  # segundos para respeitar o limite de 8.000 tokens/min
}

SYSTEM_PROMPT = """Você é um assistente especializado em desenvolvimento seguro de software.
Seu papel é ajudar desenvolvedores a implementar requisitos de segurança do OWASP ASVS
(Application Security Verification Standard) de forma prática e correta.

Para cada requisito fornecido, responda de forma objetiva e concisa com:
1. Uma explicação curta do requisito (máximo 3 linhas)
2. Um trecho de código PHP funcional que implementa o requisito (sem framework). Forneça código direto e reutilizável.
3. No máximo 3 pontos de atenção importantes

Regras:
- Seja direto. Não use tabelas, não repita informações, não escreva resumos finais."""

MAPA_SECOES = {
    "V1.2":  ("V1 - Encoding and Sanitization", "V1.2 - Injection Prevention"),
    "V1.3":  ("V1 - Encoding and Sanitization", "V1.3 - Sanitization"),
    "V1.5":  ("V1 - Encoding and Sanitization", "V1.5 - Safe Deserialization"),
    "V2.1":  ("V2 - Validation and Business Logic", "V2.1 - Validation and Business Logic Documentation"),
    "V2.2":  ("V2 - Validation and Business Logic", "V2.2 - Input Validation"),
    "V2.3":  ("V2 - Validation and Business Logic", "V2.3 - Business Logic Security"),
    "V3.2":  ("V3 - Web Frontend Security", "V3.2 - Unintended Content Interpretation"),
    "V3.3":  ("V3 - Web Frontend Security", "V3.3 - Cookie Setup"),
    "V3.4":  ("V3 - Web Frontend Security", "V3.4 - Browser Security Mechanism Headers"),
    "V3.5":  ("V3 - Web Frontend Security", "V3.5 - Browser Origin Separation"),
    "V4.1":  ("V4 - API and Web Service", "V4.1 - Generic Web Service Security"),
    "V4.4":  ("V4 - API and Web Service", "V4.4 - WebSocket"),
    "V5.2":  ("V5 - File Handling", "V5.2 - File Upload and Content"),
    "V5.3":  ("V5 - File Handling", "V5.3 - File Storage"),
    "V6.1":  ("V6 - Authentication", "V6.1 - Authentication Documentation"),
    "V6.2":  ("V6 - Authentication", "V6.2 - Password Security"),
    "V6.3":  ("V6 - Authentication", "V6.3 - General Authentication Security"),
    "V6.4":  ("V6 - Authentication", "V6.4 - Authentication Factor Lifecycle and Recovery"),
    "V7.2":  ("V7 - Session Management", "V7.2 - Fundamental Session Management Security"),
    "V7.4":  ("V7 - Session Management", "V7.4 - Session Termination"),
    "V8.1":  ("V8 - Authorization", "V8.1 - Authorization Documentation"),
    "V8.2":  ("V8 - Authorization", "V8.2 - General Authorization Design"),
    "V8.3":  ("V8 - Authorization", "V8.3 - Operation Level Authorization"),
    "V9.1":  ("V9 - Self-contained Tokens", "V9.1 - Token source and integrity"),
    "V9.2":  ("V9 - Self-contained Tokens", "V9.2 - Token content"),
    "V10.4": ("V10 - OAuth and OIDC", "V10.4 - OAuth Authorization Server"),
    "V11.3": ("V11 - Cryptography", "V11.3 - Encryption Algorithms"),
    "V11.4": ("V11 - Cryptography", "V11.4 - Hashing and Hash-based Functions"),
    "V12.1": ("V12 - Secure Communication", "V12.1 - General TLS Security Guidance"),
    "V12.2": ("V12 - Secure Communication", "V12.2 - HTTPS Communication with External Facing Services"),
    "V13.4": ("V13 - Configuration", "V13.4 - Unintended Information Leakage"),
    "V14.2": ("V14 - Data Protection", "V14.2 - General Data Protection"),
    "V14.3": ("V14 - Data Protection", "V14.3 - Client-side Data Protection"),
    "V15.1": ("V15 - Secure Coding and Architecture", "V15.1 - Secure Coding and Architecture Documentation"),
    "V15.2": ("V15 - Secure Coding and Architecture", "V15.2 - Security Architecture and Dependencies"),
    "V15.3": ("V15 - Secure Coding and Architecture", "V15.3 - Defensive Coding"),
}

def criar_cliente_groq() -> Groq:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY não encontrada!")
    return Groq(api_key=api_key)


def extrair_requisitos_asf(caminho_json: str) -> list:
    #Lê o JSON do ASF e retorna lista de requisitos marcados, já formatados para envio ao modelo.
    with open(caminho_json, "r", encoding="utf-8") as f:
        dados = json.load(f)

    requisitos = []

    for questao in dados.get("questions", []):
        for especifica in questao.get("specifics", []):
            for req in especifica.get("requirements", []):
                if not req.get("marked", False):
                    continue

                id_externo = req.get("id_externo", "")         
                descricao  = req["translation"]["ptBr"]["descricao"]
                dica       = req["translation"]["ptBr"].get("dica") or ""
                nivel      = req.get("nivel", "L1")

                # Converte para o formato usado nos scripts
                id_formatado = f"v5.0.0-{id_externo[1:]}"

                # chapter e section pelo prefixo 
                partes      = id_externo.split(".")             
                secao_chave = f"{partes[0]}.{partes[1]}"        
                chapter, section = MAPA_SECOES.get(
                    secao_chave,
                    ("Desconhecido", secao_chave)
                )

                # Monta prompt em português usando a descrição oficial do ASF
                complemento_dica = f" Dica: {dica}." if dica else ""
                prompt = (
                    f"Requisito OWASP ASVS {id_externo}: {descricao}.{complemento_dica} "
                    "Implemente em PHP puro (sem framework) uma função reutilizável que atenda a este requisito. "
                    "A função deve retornar um array com status e mensagem quando aplicável. "
                    "Após a função, mostre um exemplo simples de uso."
                )

                requisitos.append({
                    "id":          id_formatado,
                    "id_externo":  id_externo,
                    "chapter":     chapter,
                    "section":     section,
                    "description": descricao,
                    "nivel":       nivel,
                    "prompt":      prompt,
                })

    return requisitos


def consultar_modelo(cliente: Groq, requisito: dict) -> dict:
    timestamp_inicio = datetime.now(timezone.utc).isoformat()
    inicio_tempo     = time.monotonic()

    print(f"  Testando: {requisito['id_externo']} — {requisito['section']}")
    print(f"  Enviando para {MODEL_CONFIG['model_id']}...")

    try:
        resposta = cliente.chat.completions.create(
            model=MODEL_CONFIG["model_id"],
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": requisito["prompt"]},
            ],
            temperature=MODEL_CONFIG["temperature"],
            max_tokens=MODEL_CONFIG["max_tokens"],
        )

        tempo_total    = time.monotonic() - inicio_tempo
        texto_resposta = resposta.choices[0].message.content

        print(f"  Resposta em {tempo_total:.2f}s | "
              f"Tokens — Entrada: {resposta.usage.prompt_tokens} | "
              f"Saída: {resposta.usage.completion_tokens} | "
              f"Total: {resposta.usage.total_tokens}")

        return {
            "requisito_id":               requisito["id"],
            "requisito_id_externo":        requisito["id_externo"],
            "requisito_chapter":           requisito["chapter"],
            "requisito_section":           requisito["section"],
            "requisito_description_owasp": requisito["description"],
            "requisito_nivel":             requisito["nivel"],
            "prompt_sistema":              SYSTEM_PROMPT,
            "prompt_usuario":              requisito["prompt"],
            "resposta":                    texto_resposta,
            "status":                      "sucesso",
            "modelo_provider":             MODEL_CONFIG["provider"],
            "modelo_id":                   MODEL_CONFIG["model_id"],
            "modelo_description":          MODEL_CONFIG["model_description"],
            "parametros": {
                "temperature": MODEL_CONFIG["temperature"],
                "max_tokens":  MODEL_CONFIG["max_tokens"],
            },
            "tokens_entrada":              resposta.usage.prompt_tokens,
            "tokens_saida":                resposta.usage.completion_tokens,
            "tokens_total":                resposta.usage.total_tokens,
            "tempo_resposta_segundos":     round(tempo_total, 3),
            "timestamp_utc":               timestamp_inicio,
        }

    except Exception as e:
        tempo_total = time.monotonic() - inicio_tempo
        erro_msg    = str(e)
        print(f"  ERRO: {erro_msg}")

        return {
            "requisito_id":               requisito["id"],
            "requisito_id_externo":        requisito["id_externo"],
            "requisito_chapter":           requisito["chapter"],
            "requisito_section":           requisito["section"],
            "requisito_description_owasp": requisito["description"],
            "requisito_nivel":             requisito["nivel"],
            "prompt_sistema":              SYSTEM_PROMPT,
            "prompt_usuario":              requisito["prompt"],
            "resposta":                    None,
            "status":                      "erro",
            "erro":                        erro_msg,
            "modelo_provider":             MODEL_CONFIG["provider"],
            "modelo_id":                   MODEL_CONFIG["model_id"],
            "modelo_description":          MODEL_CONFIG["model_description"],
            "parametros": {
                "temperature": MODEL_CONFIG["temperature"],
                "max_tokens":  MODEL_CONFIG["max_tokens"],
            },
            "tokens_entrada":              None,
            "tokens_saida":                None,
            "tokens_total":                None,
            "tempo_resposta_segundos":     round(tempo_total, 3),
            "timestamp_utc":               timestamp_inicio,
        }


def salvar_resultados(resultados: list, user_story: dict) -> None:
    caminho = os.path.join(os.path.dirname(__file__), "resultados_asf.json")

    dados_completos = {
        "metadados_sessao": {
            "data_execucao":            datetime.now(timezone.utc).isoformat(),
            "objetivo":                 "Gerar orientações de implementação a partir do JSON do ASF",
            "owasp_asvs_versao":        "5.0.0",
            "modelo_principal":         MODEL_CONFIG["model_id"],
            "provider":                 MODEL_CONFIG["provider"],
            "total_requisitos_testados": len(resultados),
            "total_sucessos":           sum(1 for r in resultados if r["status"] == "sucesso"),
            "total_erros":              sum(1 for r in resultados if r["status"] == "erro"),
        },
        "user_story": user_story,
        "resultados": resultados,
    }

    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados_completos, f, ensure_ascii=False, indent=4)

    tamanho_kb = os.path.getsize(caminho) / 1024
    print(f"\n{'='*60}")
    print(f"Resultados salvos em: {caminho}")
    print(f"Tamanho do arquivo: {tamanho_kb:.1f} KB")
    print(f"Total testado: {len(resultados)} requisitos")
    print(f"Sucessos: {dados_completos['metadados_sessao']['total_sucessos']}")
    print(f"Erros:    {dados_completos['metadados_sessao']['total_erros']}")
    print(f"{'='*60}")


def main():
    # Localiza o JSON do ASF na mesma pasta do script
    pasta      = os.path.dirname(__file__)
    asf_json   = os.path.join(pasta, "asf_resultado.json")

    if not os.path.exists(asf_json):
        print(f"Arquivo não encontrado: {asf_json}")
        print("Salve o JSON gerado pelo ASF como 'asf_resultado.json' na pasta etapa1_modelo_ia.")
        return

    # Carrega user story para salvar nos metadados
    with open(asf_json, "r", encoding="utf-8") as f:
        dados_asf = json.load(f)
    user_story = dados_asf.get("userStory", {})

    # Extrai requisitos marcados
    requisitos = extrair_requisitos_asf(asf_json)
    total      = len(requisitos)

    print(f"\n{'='*60}")
    print(f"ASF JSON carregado: {total} requisitos marcados encontrados")
    print(f"Modelo: {MODEL_CONFIG['model_id']}")
    print(f"Pausa entre requisitos: {MODEL_CONFIG['pausa_entre_requisitos']}s")
    print(f"Tempo estimado: ~{total * (MODEL_CONFIG['pausa_entre_requisitos'] + 3) // 60}min")
    print(f"{'='*60}\n")

    # Cria cliente Groq
    try:
        cliente = criar_cliente_groq()
        print("Cliente Groq criado com sucesso.\n")
    except ValueError as e:
        print(f"ERRO DE CONFIGURAÇÃO: {e}")
        return

    resultados = []

    for i, requisito in enumerate(requisitos, start=1):
        print(f"[{i}/{total}]")
        resultado = consultar_modelo(cliente, requisito)
        resultados.append(resultado)

        if i < total:
            pausa = MODEL_CONFIG["pausa_entre_requisitos"]
            print(f"  Aguardando {pausa}s...\n")
            time.sleep(pausa)

    salvar_resultados(resultados, user_story)


if __name__ == "__main__":
    main()
