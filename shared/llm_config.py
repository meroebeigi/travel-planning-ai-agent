"""Local credential loading. Never log settings or secret values."""
import os
from pathlib import Path
from urllib.parse import urlparse
from dotenv import dotenv_values

def create_client(env_file=None):
    """Return (OpenAI client, deployment/model). Does not send an API request."""
    from openai import OpenAI
    path = Path(env_file or os.environ.get("TRAVEL_ENV_FILE", ".env")).expanduser()
    values = {**(dotenv_values(path) if path.is_file() else {}), **os.environ}
    endpoint = values.get("AZURE_OPENAI_ENDPOINT") or values.get("OPENAI_ENDPOINT") or ""
    parsed = urlparse(endpoint)
    if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment
            or not (parsed.hostname or "").endswith((".openai.azure.com", ".services.ai.azure.com", ".cognitiveservices.azure.com"))
            or parsed.path.rstrip("/") not in ("", "/openai", "/openai/v1")):
        raise ValueError("Configure an Azure OpenAI resource endpoint")
    key = values.get("AZURE_OPENAI_API_KEY") or values.get("OPENAI_API_KEY")
    model = values.get("AZURE_OPENAI_DEPLOYMENT")
    if not key or not model:
        raise ValueError("Configure the Azure OpenAI API key and deployment")
    endpoint = f"https://{parsed.netloc}/openai/v1/"
    return OpenAI(api_key=key, base_url=endpoint, timeout=30, max_retries=0), model
