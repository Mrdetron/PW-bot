import json
import asyncio
import httpx

BASE = "https://api.penpencil.co"
BATCH = "upsc-ncert-foundation--hinglish--888340"

with open("session.json") as f:
    token = next(iter(json.load(f).values()))

HEADERS = {
    "Authorization": f"Bearer {token}",
    "client-type": "MOBILE"
}

async def main():
    async with httpx.AsyncClient(timeout=30) as client:

        r = await client.get(
            f"{BASE}/v3/batches/{BATCH}/details",
            headers=HEADERS
        )
        r.raise_for_status()

        subjects = r.json()["data"].get("subjects", [])

        for subject in subjects:
            name = subject.get("subject")
            slug = subject.get("slug")

            print(f"\n{'='*35}")
            print("SUBJECT:", name)
            print("SLUG:", slug)

            url = f"{BASE}/v2/batches/{BATCH}/subject/{slug}/topics"

            try:
                response = await client.get(
                    url,
                    params={"page": 1},
                    headers=HEADERS
                )

                print("STATUS:", response.status_code)

                result = response.json()

                if response.status_code == 200:
                    data = result.get("data", [])
                    if isinstance(data, dict):
                        data = data.get("topics", data.get("docs", []))

                    for topic in data:
                        print(
                            "TOPIC:", topic.get("name"),
                            "| SLUG:", topic.get("slug"),
                            "| ID:", topic.get("_id")
                        )
                else:
                    print(response.text[:500])

            except Exception as e:
                print("ERROR:", str(e))

asyncio.run(main())
