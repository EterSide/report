"""
Document Loader — 사용자 업로드 파일(PDF, TXT, CSV 등) 텍스트 추출
"""
import io

def parse_file_content(filename: str, file_bytes: bytes) -> str:
    """단일 파일의 바이트 배열을 받아 텍스트로 추출합니다."""
    ext = filename.lower().split(".")[-1]
    
    try:
        if ext in ["txt", "md", "csv"]:
            return file_bytes.decode("utf-8", errors="replace")
            
        elif ext == "pdf":
            try:
                import PyPDF2
                pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
                text = ""
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
                return text
            except ImportError:
                return f"[System: PyPDF2 is not installed. Cannot parse {filename}]"
                
        else:
            return f"[System: Unsupported file type for {filename}]"
            
    except Exception as e:
        return f"[System: Error parsing {filename} - {str(e)}]"
