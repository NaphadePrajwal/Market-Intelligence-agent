import requests

BASE_URL = "http://localhost:8000"

endpoints = [
    "/api/health",
    "/api/analytics/overview",
    "/api/analytics/workflows",
    "/api/analytics/agents",
    "/api/analytics/recommendations",
    "/api/scheduler/",
    "/api/templates/",
    "/api/export/history/list"
]

print("Testing Backend APIs...")
for ep in endpoints:
    url = f"{BASE_URL}{ep}"
    try:
        response = requests.get(url)
        if response.status_code == 200:
            print(f"✅ {ep}: 200 OK")
        else:
            print(f"❌ {ep}: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"💥 {ep}: {e}")
