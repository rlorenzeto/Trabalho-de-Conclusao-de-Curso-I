import json
import os
import re
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Preformatted,
    HRFlowable, PageBreak, KeepTogether, Table, TableStyle
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ── Cores ────────────────────────────────────────────────────────────────────
COR_TITULO     = colors.HexColor("#1a237e")   # azul escuro
COR_SECAO      = colors.HexColor("#283593")
COR_REQ_HEADER = colors.HexColor("#e8eaf6")   # azul claro (fundo)
COR_CODE_BG    = colors.HexColor("#f5f5f5")   # cinza claro
COR_ATENCAO    = colors.HexColor("#e53935")   # vermelho
COR_LINHA      = colors.HexColor("#9fa8da")
COR_TEXTO      = colors.HexColor("#212121")
COR_SUBTITULO  = colors.HexColor("#3949ab")

# ── Estilos ───────────────────────────────────────────────────────────────────
def criar_estilos():
    s = getSampleStyleSheet()

    estilos = {
        "capa_titulo": ParagraphStyle(
            "capa_titulo",
            fontName="Helvetica-Bold",
            fontSize=26,
            textColor=COR_TITULO,
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "capa_subtitulo": ParagraphStyle(
            "capa_subtitulo",
            fontName="Helvetica",
            fontSize=14,
            textColor=COR_SECAO,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "capa_meta": ParagraphStyle(
            "capa_meta",
            fontName="Helvetica",
            fontSize=10,
            textColor=colors.HexColor("#555555"),
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "chapter": ParagraphStyle(
            "chapter",
            fontName="Helvetica-Bold",
            fontSize=15,
            textColor=COR_TITULO,
            spaceBefore=18,
            spaceAfter=6,
            borderPad=4,
        ),
        "req_id": ParagraphStyle(
            "req_id",
            fontName="Helvetica-Bold",
            fontSize=13,
            textColor=COR_SECAO,
            spaceBefore=12,
            spaceAfter=4,
        ),
        "secao_header": ParagraphStyle(
            "secao_header",
            fontName="Helvetica-Bold",
            fontSize=11,
            textColor=COR_SUBTITULO,
            spaceBefore=8,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "body",
            fontName="Helvetica",
            fontSize=10,
            textColor=COR_TEXTO,
            leading=15,
            spaceAfter=4,
            alignment=TA_JUSTIFY,
        ),
        "lista": ParagraphStyle(
            "lista",
            fontName="Helvetica",
            fontSize=10,
            textColor=COR_TEXTO,
            leading=14,
            leftIndent=14,
            spaceAfter=3,
        ),
        "code": ParagraphStyle(
            "code",
            fontName="Courier",
            fontSize=8.5,
            textColor=colors.HexColor("#1a237e"),
            leading=12,
            leftIndent=0,
            spaceAfter=0,
            spaceBefore=0,
            backColor=COR_CODE_BG,
        ),
        "rodape": ParagraphStyle(
            "rodape",
            fontName="Helvetica",
            fontSize=8,
            textColor=colors.gray,
            alignment=TA_CENTER,
        ),
    }
    return estilos


# ── Helpers de texto ─────────────────────────────────────────────────────────
def escapar_html(texto: str) -> str:
    """Escapa caracteres HTML especiais preservando a segurança no ReportLab."""
    texto = texto.replace('&', '&amp;')
    texto = texto.replace('<', '&lt;')
    texto = texto.replace('>', '&gt;')
    return texto

def aplicar_markdown(linha: str) -> str:
    """Extrai trechos bold/code, escapa o restante e reaplica as tags RL."""
    # Separa tokens: **bold**, `code`, e texto normal
    partes = re.split(r'(\*\*[^*]+\*\*|`[^`]+`)', linha)
    resultado = []
    for p in partes:
        if p.startswith('**') and p.endswith('**'):
            conteudo = escapar_html(p[2:-2])
            resultado.append(f'<b>{conteudo}</b>')
        elif p.startswith('`') and p.endswith('`'):
            conteudo = escapar_html(p[1:-1])
            resultado.append(f'<font name="Courier" size="9">{conteudo}</font>')
        else:
            resultado.append(escapar_html(p))
    return ''.join(resultado)


# ── Parser do markdown gerado pelo modelo ────────────────────────────────────
def parse_resposta(texto: str, estilos: dict) -> list:
    """Converte o texto markdown da resposta em elementos ReportLab."""
    elementos = []

    # Separa blocos de código do restante
    partes = re.split(r'```(?:php)?\n?(.*?)```', texto, flags=re.DOTALL)

    for idx, parte in enumerate(partes):
        if idx % 2 == 1:
            # Bloco de código — cada linha como Preformatted separado (permite quebra de página)
            codigo = parte.strip()
            linhas = codigo.split('\n')
            elementos.append(Spacer(1, 4))
            for i, linha in enumerate(linhas):
                estilo_linha = ParagraphStyle(
                    f"code_line_{idx}_{i}",
                    parent=estilos["code"],
                    spaceBefore=0,
                    spaceAfter=0,
                    leftIndent=8,
                    rightIndent=8,
                    # padding visual via margens
                    topPadding=2 if i == 0 else 0,
                    bottomPadding=2 if i == len(linhas) - 1 else 0,
                )
                elementos.append(Preformatted(linha, estilos["code"]))
            elementos.append(Spacer(1, 6))
        else:
            # Texto com markdown simples
            linhas = parte.split('\n')
            for linha in linhas:
                linha = linha.strip()
                if not linha:
                    continue

                # Cabeçalhos em negrito (**Texto**)
                if re.match(r'^\*\*[^*]+\*\*\s*$', linha):
                    texto_limpo = re.sub(r'\*\*', '', linha).strip().rstrip(':').rstrip()
                    texto_limpo = escapar_html(texto_limpo)
                    elementos.append(Spacer(1, 4))
                    elementos.append(Paragraph(texto_limpo, estilos["secao_header"]))

                # Lista numerada
                elif re.match(r'^\d+\.', linha):
                    texto_limpo = aplicar_markdown(linha)
                    elementos.append(Paragraph(f"&nbsp;&nbsp;{texto_limpo}", estilos["lista"]))

                # Parágrafo normal
                else:
                    texto_limpo = aplicar_markdown(linha)
                    # Remove linhas que são só marcadores de código
                    if texto_limpo.strip() in ('`php', '`', '```php', '```'):
                        continue
                    elementos.append(Paragraph(texto_limpo, estilos["body"]))

    return elementos


# ── Cabeçalho/rodapé de página ────────────────────────────────────────────────
def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.gray)
    canvas.drawCentredString(A4[0] / 2, 1.5 * cm,
        f"TCC 2026 — OWASP ASVS v5.0.0 — Implementações PHP | Pág. {doc.page}")
    canvas.restoreState()


# ── Capa ─────────────────────────────────────────────────────────────────────
def criar_capa(estilos: dict, metadados: dict, user_story: dict) -> list:
    elementos = []
    elementos.append(Spacer(1, 4 * cm))

    elementos.append(Paragraph("OWASP ASVS v5.0.0", estilos["capa_titulo"]))
    elementos.append(Spacer(1, 0.3 * cm))
    elementos.append(Paragraph("Guia de Implementação em PHP", estilos["capa_subtitulo"]))
    elementos.append(Spacer(1, 0.2 * cm))
    elementos.append(Paragraph("Requisitos de Segurança — Resultados do Modelo de IA", estilos["capa_meta"]))

    elementos.append(Spacer(1, 1 * cm))
    elementos.append(HRFlowable(width="80%", thickness=1.5, color=COR_LINHA, hAlign="CENTER"))
    elementos.append(Spacer(1, 1 * cm))

    # User Story
    who  = user_story.get("who", "—")
    what = user_story.get("what", "—")
    why  = user_story.get("why", "—")

    elementos.append(Paragraph("<b>User Story</b>", estilos["capa_subtitulo"]))
    elementos.append(Spacer(1, 0.3 * cm))
    data_us = [
        ["Como",     who],
        ["Quero",    what],
        ["Para que", why],
    ]
    t = Table(data_us, colWidths=[3 * cm, 11 * cm])
    t.setStyle(TableStyle([
        ('FONTNAME',    (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME',    (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE',    (0, 0), (-1, -1), 10),
        ('TEXTCOLOR',   (0, 0), (0, -1), COR_SECAO),
        ('VALIGN',      (0, 0), (-1, -1), 'TOP'),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, COR_REQ_HEADER]),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING',(0, 0), (-1, -1), 8),
        ('TOPPADDING',  (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING',(0, 0), (-1, -1), 6),
        ('BOX',         (0, 0), (-1, -1), 0.5, COR_LINHA),
        ('INNERGRID',   (0, 0), (-1, -1), 0.3, COR_LINHA),
    ]))
    elementos.append(t)

    elementos.append(Spacer(1, 1 * cm))
    elementos.append(HRFlowable(width="80%", thickness=1.5, color=COR_LINHA, hAlign="CENTER"))
    elementos.append(Spacer(1, 0.8 * cm))

    # Metadados
    data_exec = metadados.get("data_execucao", "")[:10]
    modelo    = metadados.get("modelo_principal", "—")
    total     = metadados.get("total_requisitos_testados", 0)
    sucessos  = metadados.get("total_sucessos", 0)

    elementos.append(Paragraph(f"Modelo: <b>{modelo}</b>", estilos["capa_meta"]))
    elementos.append(Paragraph(f"Data de execução: <b>{data_exec}</b>", estilos["capa_meta"]))
    elementos.append(Paragraph(f"Requisitos processados: <b>{total}</b> | Sucessos: <b>{sucessos}</b>", estilos["capa_meta"]))

    elementos.append(PageBreak())
    return elementos


# ── Principal ─────────────────────────────────────────────────────────────────
def main():
    pasta     = os.path.dirname(__file__)
    json_path = os.path.join(pasta, "resultados_asf.json")
    pdf_path  = os.path.join(pasta, "resultados_asvs.pdf")

    with open(json_path, "r", encoding="utf-8") as f:
        dados = json.load(f)

    metadados   = dados["metadados_sessao"]
    user_story  = dados["user_story"]
    resultados  = dados["resultados"]

    estilos = criar_estilos()

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=2.2 * cm,
        leftMargin=2.2 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.5 * cm,
        title="OWASP ASVS v5.0.0 — Implementações PHP",
        author="TCC 2026",
    )

    story = criar_capa(estilos, metadados, user_story)

    # Agrupa por chapter
    chapters = {}
    for r in resultados:
        ch = r["requisito_chapter"]
        chapters.setdefault(ch, []).append(r)

    for chapter, reqs in chapters.items():
        # Título do capítulo
        story.append(Paragraph(chapter, estilos["chapter"]))
        story.append(HRFlowable(width="100%", thickness=1, color=COR_LINHA))
        story.append(Spacer(1, 6))

        for req in reqs:
            bloco = []

            # Cabeçalho do requisito
            id_ext  = req["requisito_id_externo"]
            secao   = req["requisito_section"]
            nivel   = req.get("requisito_nivel", "L1")
            desc_en = req.get("requisito_description_owasp", "")

            header_data = [[
                Paragraph(f"<b>{id_ext}</b> &nbsp;|&nbsp; {secao}", estilos["req_id"]),
                Paragraph(f"<b>{nivel}</b>", estilos["req_id"]),
            ]]
            header_table = Table(header_data, colWidths=[13.5 * cm, 3 * cm])
            header_table.setStyle(TableStyle([
                ('BACKGROUND',   (0, 0), (-1, -1), COR_REQ_HEADER),
                ('BOX',          (0, 0), (-1, -1), 0.5, COR_LINHA),
                ('LEFTPADDING',  (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING',   (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING',(0, 0), (-1, -1), 6),
                ('VALIGN',       (0, 0), (-1, -1), 'MIDDLE'),
                ('ALIGN',        (1, 0), (1, 0),   'RIGHT'),
            ]))
            bloco.append(header_table)
            bloco.append(Spacer(1, 4))

            # Descrição original OWASP (em itálico, menor)
            if desc_en:
                bloco.append(Paragraph(
                    f'<i><font color="#666666" size="8">{desc_en}</font></i>',
                    estilos["body"]
                ))
                bloco.append(Spacer(1, 4))

            # Resposta formatada
            resposta_elementos = parse_resposta(req.get("resposta", ""), estilos)
            bloco.extend(resposta_elementos)

            # Metadados do modelo
            tempo   = req.get("tempo_resposta_segundos", "—")
            tokens  = req.get("tokens_total", "—")
            bloco.append(Spacer(1, 4))
            bloco.append(Paragraph(
                f'<font color="#999999" size="8">Tempo de resposta: {tempo}s | Tokens: {tokens}</font>',
                estilos["body"]
            ))
            bloco.append(HRFlowable(width="100%", thickness=0.3, color=COR_LINHA))
            bloco.append(Spacer(1, 10))

            story.append(KeepTogether(bloco[:6]))  # mantém cabeçalho junto
            story.extend(bloco[6:])

    doc.build(story, onFirstPage=rodape, onLaterPages=rodape)
    tamanho_kb = os.path.getsize(pdf_path) / 1024
    print(f"PDF gerado: {pdf_path}")
    print(f"Tamanho: {tamanho_kb:.1f} KB")


if __name__ == "__main__":
    main()
