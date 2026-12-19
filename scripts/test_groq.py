from dotenv import load_dotenv
import os
from groq import Groq

load_dotenv(override=True)
raw_key = os.getenv("GROQ_API_KEY")

if not raw_key:
    print("GROQ_API_KEY tidak ditemukan di .env!")
    exit(1)

clean_key = raw_key.strip().strip('"').strip("'")
print(f"Key length: {len(clean_key)}")
print(f"Preview: {clean_key[:7]}...{clean_key[-4:]}")

try:
    client = Groq(api_key=clean_key)
    models = client.models.list()
    print("Koneksi Groq BERHASIL! Model list:")
    for m in models.data[:3]:
        print(f" - {m.id}")
except Exception as e:
    print(f"Koneksi Groq GAGAL: {e}")
