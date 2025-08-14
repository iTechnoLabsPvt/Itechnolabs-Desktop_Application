import os
import openai
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from database.database import get_db, fetch_logs_from_db

# --- Azure OpenAI Embedding Setup ---
openai.api_type = "azure"
openai.api_base = os.getenv("AZURE_OPENAI_ENDPOINT")
openai.api_key = os.getenv("AZURE_OPENAI_KEY")
openai.api_version = "2024-02-15-preview"
from datetime import datetime, timezone

from openai import OpenAI
import os

client = OpenAI(
    api_key=os.getenv("AZURE_SPEECH_KEY"),
    base_url="https://ai-juan1966ai784048779803.services.ai.azure.com/models",  # e.g. "https://your-resource.openai.azure.com/openai/deployments"
)

def get_log_embedding(log_text: str) -> list[float]:
    print("start")
    response = client.embeddings.create(
        input=log_text,
        model=os.getenv("AZURE_OPENAI_EMBEDDING_MODEL")  # e.g. "text-embedding-ada-002"
    )
    print("done")

    return response.data[0].embedding

# --- Azure AI Search Setup ---
search_key = os.getenv("AZURE_SEARCH_KEY")
search_endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
index_name = os.getenv("AZURE_SEARCH_INDEX")
credential = AzureKeyCredential(search_key)

# --- Upload Log Document with Vector ---
def upload_log_to_ai_search(log, embedding):
    search_client = SearchClient(endpoint=search_endpoint, index_name=index_name, credential=credential)

    doc = {
        "id": str(log.id),
        "userId": str(log.user_id),
        "osType": log.os_type,
        "osVersion": log.os_version,
        "errorCode": log.error_code,
        "errorMessage": log.message,
        "logText": log.resolution,
        "createdAt": log.timestamp.astimezone(timezone.utc).isoformat(),
        "commands":log.command,
        "logEmbedding": embedding,
        "docurl":log.url
    }

    result = search_client.upload_documents(documents=[doc])
    print("✅ Uploaded:", result)

def is_duplicate_error_code(error_code: str) -> bool:
    search_client = SearchClient(endpoint=search_endpoint, index_name=index_name, credential=credential)
    filter_query = f"errorCode eq '{error_code}'"
    results = search_client.search(search_text="", filter=filter_query, top=1)
    return any(True for _ in results)

def process_logs():
    db_gen = get_db()
    db = next(db_gen)

    logs = fetch_logs_from_db(db)

    for log in logs:
        # Check if the errorCode is already indexed
        if is_duplicate_error_code("0x80073D02"):
            print(f"⚠️ Skipping duplicate errorCode: {log.message}")
            continue

        # Get embedding and upload
        embedding = get_log_embedding(log.message)
        upload_log_to_ai_search(log, embedding)

        # Mark log as processed in DB
        log.status = "processed"
        db.commit()

    db.close()


# --- Main Entry ---
def main():
    try:
        print("🔍 Starting log embedding and upload to Azure AI Search...")
        process_logs()
        print("✅ All logs processed successfully.")
    except Exception as e:
        print("❌ Error during processing:", str(e))

if __name__ == "__main__":
    main()

