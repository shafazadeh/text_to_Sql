
import httpx

from src.config import settings


base_url = settings.llm_base_url.rstrip("/")

headers = {
    "Authorization": (
        f"Bearer {settings.api_key.get_secret_value()}"
    ),
    "Content-Type": "application/json",
}

print("Base URL:", base_url)
print("Model:", settings.llm_model)

with httpx.Client(timeout=30) as client:

    print("\n===== TEST 1: API KEY =====")

    response = client.get(
        f"{base_url}/key",
        headers=headers,
    )

    print("Status:", response.status_code)
    print("Response:", response.text)

    print("\n===== TEST 2: CHAT COMPLETION =====")

    response = client.post(
        f"{base_url}/chat/completions",
        headers=headers,
        json={
            "model": settings.llm_model,
            "messages": [
                {
                    "role": "user",
                    "content": "Say hello"
                }
            ],
            "max_tokens": 20,
        },
    )

    print("Status:", response.status_code)
    print("Content-Type:", response.headers.get("content-type"))
    print("Response:", response.text)
