from azure.search.documents import SearchClient
from azure.search.documents.models import VectorQuery
import requests
import os
from azure.core.credentials import AzureKeyCredential
import json
from routes.l34h import AZURE_SPEECH_ENDPOINT
from embeddings import get_log_embedding
search_key = os.getenv("AZURE_SEARCH_KEY")
search_endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
index_name = os.getenv("AZURE_SEARCH_INDEX")
credential = AzureKeyCredential(search_key)
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorQuery



def semantic_search_logs(query_text: str, error_code: str, os_type: str, top_k: int = 1):
    search_client = SearchClient(endpoint=search_endpoint, index_name=index_name, credential=credential)
    query_embedding = get_log_embedding(query_text)

    url = f"{search_endpoint}/indexes/{index_name}/docs/search?api-version=2024-07-01"
    headers = {
        "Content-Type": "application/json",
        "api-key": search_key
    }
    windows_types = ["Windows", "Windows_NT"]
    linux_types = ["Linux", "linux"]
    mac_types = ["Darwin", "Mac", "macOS", "mac"]



    # Map to group
    if os_type in windows_types:
        os_type_group = windows_types
    elif os_type in linux_types:
        os_type_group = linux_types
    elif os_type in mac_types:
        os_type_group = mac_types
    else:
        os_type_group = [os_type]  # Fallback

    # Build the filter expression
    os_type_filter = " or ".join([f"osType eq '{os}'" for os in os_type_group])
    filter_expression = f"errorCode eq '{error_code}' and ({os_type_filter})"
    # Build the OData filter expression for errorCode and osType
    #filter_expression = f"errorCode eq '{error_code}' and osType eq '{os_type}'"

    payload = {
        "vectorQueries": [
            {
                "kind": "vector",
                "vector": query_embedding,
                "fields": "logEmbedding",
                "k": top_k
            }
        ],
        "search": "",
        "filter": filter_expression
    }

    response = requests.post(url, headers=headers, data=json.dumps(payload))
    #print("Status Code:", response.status_code)
    #print("Response:", response.text)

    if response.status_code == 200:
        return response.json().get("value", [])
    else:
        return []


# Sample test
#logs = semantic_search_logs("chrome crash", error_code="0x80070005", os_type="Windows")

#for i, log in enumerate(logs, 1):
#       print(f"{i}. {log}")
