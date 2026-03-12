# 백엔드 가상환경 생성 및 패키지 설치
python -m venv .venv
.venv\Scripts\activate

pip install -r backend/requirements.txt

# .env 파일 생성
copy .env.example .env
# .env 파일을 열고 API 키 입력
notepad .env
