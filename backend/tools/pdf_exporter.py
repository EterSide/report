"""
PDF Exporter — Markdown을 HTML로 변환 후 WeasyPrint로 PDF 생성
"""
import os
import uuid
import markdown as md
from jinja2 import Template
from pathlib import Path

REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(exist_ok=True)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&display=swap');

  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    font-family: 'Noto Sans KR', 'Malgun Gothic', sans-serif;
    font-size: 11pt;
    line-height: 1.8;
    color: #1a1a2e;
    background: #ffffff;
  }

  .page {
    max-width: 800px;
    margin: 0 auto;
    padding: 40px;
  }

  .report-header {
    border-bottom: 3px solid #4a6fa5;
    padding-bottom: 20px;
    margin-bottom: 30px;
  }

  h1 {
    font-size: 24pt;
    font-weight: 700;
    color: #1a1a2e;
    margin-bottom: 8px;
  }

  h2 {
    font-size: 16pt;
    font-weight: 700;
    color: #4a6fa5;
    margin-top: 28px;
    margin-bottom: 12px;
    padding-bottom: 6px;
    border-bottom: 1px solid #e0e0e0;
  }

  h3 {
    font-size: 13pt;
    font-weight: 500;
    color: #2c3e50;
    margin-top: 20px;
    margin-bottom: 8px;
  }

  p {
    margin-bottom: 12px;
    text-align: justify;
  }

  ul, ol {
    margin-left: 24px;
    margin-bottom: 12px;
  }

  li { margin-bottom: 6px; }

  strong { color: #2c3e50; }

  em { color: #7f8c8d; font-size: 10pt; }

  hr {
    border: none;
    border-top: 1px solid #e0e0e0;
    margin: 24px 0;
  }

  blockquote {
    border-left: 4px solid #4a6fa5;
    padding: 8px 16px;
    margin: 12px 0;
    background: #f8f9fa;
    color: #555;
    border-radius: 0 4px 4px 0;
  }

  code {
    background: #f4f4f4;
    padding: 2px 6px;
    border-radius: 3px;
    font-size: 10pt;
  }

  img {
    max-width: 100%;
    height: auto;
    display: block;
    margin: 20px auto;
    border-radius: 6px;
    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
  }

  .footer {
    margin-top: 40px;
    padding-top: 16px;
    border-top: 1px solid #e0e0e0;
    font-size: 9pt;
    color: #999;
    text-align: center;
  }

  @page {
    margin: 20mm 15mm;
    @bottom-right {
      content: "페이지 " counter(page);
      font-size: 9pt;
      color: #999;
    }
  }
</style>
</head>
<body>
<div class="page">
  {{ content }}
  <div class="footer">본 리포트는 AI Multi-Agent Research System에 의해 자동 생성되었습니다.</div>
</div>
</body>
</html>"""


def export_to_pdf(markdown_text: str, task_id: str) -> str:
    """Markdown → HTML → PDF 변환 후 파일 경로 반환"""
    try:
        from weasyprint import HTML

        # Markdown → HTML
        html_content = md.markdown(
            markdown_text,
            extensions=["extra", "toc", "nl2br"],
        )

        # Jinja2로 템플릿 렌더링
        template = Template(HTML_TEMPLATE)
        full_html = template.render(content=html_content)

        # PDF 저장
        pdf_filename = f"report_{task_id}.pdf"
        pdf_path = str(REPORTS_DIR / pdf_filename)
        HTML(string=full_html).write_pdf(pdf_path)

        return pdf_path

    except ImportError:
        # WeasyPrint 미설치 시 HTML로 저장
        html_content = md.markdown(markdown_text, extensions=["extra", "toc", "nl2br"])
        template = Template(HTML_TEMPLATE)
        full_html = template.render(content=html_content)

        html_filename = f"report_{task_id}.html"
        html_path = str(REPORTS_DIR / html_filename)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(full_html)

        return html_path
