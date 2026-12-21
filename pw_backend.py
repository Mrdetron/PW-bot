
import httpx

BASE_URL = "https://api.penpencil.co"
ORG_ID = "5eb393ee95fab7468a79d189"

HEADERS = {
    "Content-Type": "application/json",
    "client-type": "MOBILE"
}


async def send_otp(phone):
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{BASE_URL}/v3/users/get-otp-app",
            params={"smsType": 0, "fallback": "true"},
            headers=HEADERS,
            json={
                "username": phone,
                "countryCode": "+91",
                "organizationId": ORG_ID
            }
        )
        response.raise_for_status()
        return response.json()


async def verify_otp(phone, otp):
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{BASE_URL}/v3/oauth/token",
            headers=HEADERS,
            json={
                "username": phone,
                "otp": otp,
                "grant_type": "password",
                "latitude": 0,
                "longitude": 0,
                "organizationId": ORG_ID
            }
        )
        response.raise_for_status()
        data = response.json()
        return data["data"]["access_token"]


async def get_batches(token):
    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            f"{BASE_URL}/batch-service/v1/batches/purchased-batches",
            params={
                "amount": "paid",
                "page": 1,
                "type": "ALL"
            },
            headers=headers
        )

        print("BATCH STATUS:", response.status_code)
        print("BATCH RESPONSE:", response.text[:2000])

        response.raise_for_status()
        return response.json()
async def get_batch_details(token, batch_slug):
    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            f"{BASE_URL}/v3/batches/{batch_slug}/details",
            headers=headers
        )

        print("DETAILS STATUS:", response.status_code)
        response.raise_for_status()
        return response.json()
async def get_topics(token, batch_slug, subject_slug):
    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            f"{BASE_URL}/v2/batches/{batch_slug}/subject/{subject_slug}/topics",
            params={"page": 1},
            headers=headers
        )

        response.raise_for_status()
        return response.json()
async def get_contents(token, batch_slug, subject_slug, topic_slug):
    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            f"{BASE_URL}/v2/batches/{batch_slug}/subject/{subject_slug}/contents",
            params={
                "contentType": "videos",
                "tag": topic_slug
            },
            headers=headers
        )

        response.raise_for_status()
        return response.json()

async def get_notes(token, batch_slug, subject_slug, topic_slug):
    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            f"{BASE_URL}/v2/batches/{batch_slug}/subject/{subject_slug}/contents",
            params={
                "contentType": "notes",
                "tag": topic_slug
            },
            headers=headers
        )

        response.raise_for_status()
        return response.json()
