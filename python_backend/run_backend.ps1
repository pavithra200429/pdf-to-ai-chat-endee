python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Set your environment variables before running, for example:
# $env:ENDEE_BASE_URL = "http://localhost:8080"
# $env:OPENAI_API_KEY = "your_key"

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
