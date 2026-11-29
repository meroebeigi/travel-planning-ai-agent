"""Local credential loading. Never log settings or secret values."""
import os
from pathlib import Path
from urllib.parse import urlparse
from dotenv import dotenv_values

def create_client(env_file=None):
    """Return (OpenAI client, deployment/model). Does not send an API request."""
    from openai import OpenAI
    path = Path(env_file or os.environ.get("TRAVEL_ENV_FILE", ".env")).expanduser()
    if not path.is_file():
        raise ValueError("Environment file not found; set TRAVEL_ENV_FILE")
    values = {**dotenv_values(path), **os.environ}
    endpoint = values.get("AZURE_OPENAI_ENDPOINT") or values.get("OPENAI_ENDPOINT") or values.get("OPENAI_BASE_URL")
    key = values.get("AZURE_OPENAI_API_KEY") or values.get("OPENAI_API_KEY")
    if not key:
        raise ValueError("API key is missing from environment settings")
    if endpoint:
        parsed = urlparse(endpoint)
        host = parsed.hostname or ""
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Use a valid HTTPS API base endpoint without credentials or query parameters")
        if host.endswith((".openai.azure.com", ".services.ai.azure.com", ".cognitiveservices.azure.com")):
            model = values.get("AZURE_OPENAI_DEPLOYMENT")
            if not model:
                raise ValueError("AZURE_OPENAI_DEPLOYMENT is required")
            if parsed.path.rstrip("/") not in ("", "/openai", "/openai/v1"):
                raise ValueError("Use the Azure resource root or /openai/v1 endpoint")
            endpoint = f"https://{parsed.netloc}/openai/v1/"
        elif host == "api.openai.com":
            model = values.get("OPENAI_MODEL")
            endpoint = "https://api.openai.com/v1"
        else:
            raise ValueError("Unsupported API host; configure an OpenAI or Azure OpenAI endpoint")
    else:
        model = values.get("OPENAI_MODEL")
        endpoint = "https://api.openai.com/v1"
    if not model:
        raise ValueError("Set OPENAI_MODEL or the Azure deployment name")
    return OpenAI(api_key=key, base_url=endpoint, timeout=30, max_retries=0), model
