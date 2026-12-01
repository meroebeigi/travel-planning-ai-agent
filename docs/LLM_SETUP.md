# Azure/OpenAI setup

Set TRAVEL_ENV_FILE to an existing local .env path before starting the Gradio app. Never commit that file. Each teammate uses their own path and credentials.

```powershell
$env:TRAVEL_ENV_FILE = 'C:\path\to\your\.env'
python -m pip install -r requirements.txt
```

```python
from shared.llm_config import create_client
client, deployment = create_client()
```

Supports OPENAI_API_KEY with OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT, or AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT. Restaurant AI selection requires an Azure deployment. Existing process environment values take precedence. Azure resource roots normalize to /openai/v1/. Unsupported hosts and malformed endpoints are rejected. Do not print the client configuration or env contents.

Client construction was checked locally without a network request. Authentication, deployment compatibility and inference have not been tested. This loader does not yet add AI reasoning to recommend(), and Azure credentials do not replace the restaurant discovery provider.
