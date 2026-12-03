"""Verify the disposable Compose stack over its frontend reverse proxy."""
import json
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

origin, project = sys.argv[1:]
compose = ["docker", "compose", "-p", project, "-f", "docker-compose.yml", "-f", "docker-compose.app.yml"]
suffix = secrets.token_hex(4)
email = f"dashboard-{suffix}@example.org"
password = secrets.token_urlsafe(24)


def call(path, *, data=None, token=None, expected=200):
    headers = {}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(
        origin + path, headers=headers,
        data=json.dumps(data).encode() if data is not None else None,
    )
    try:
        response = urlopen(request, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        if response.status != expected:
            raise RuntimeError(f"{path} returned HTTP {response.status}, expected {expected}")
        body = response.read()
        return json.loads(body) if response.headers.get_content_type() == "application/json" else body


assert b"<title>IT Asset Management</title>" in call("/")
credentials = {"email": email, "password": password}
user = call("/api/v1/auth/register", data={**credentials, "full_name": "Dashboard QA"}, expected=201)
subprocess.run([
    *compose, "exec", "-T", "api", "python", "-m", "app.manage_roles", email, "manager",
], check=True)
token = call("/api/v1/auth/login", data=credentials)["access_token"]
category = call("/api/v1/categories", token=token, data={"name": f"QA {suffix}"}, expected=201)
asset = call("/api/v1/assets", token=token, data={
    "asset_tag": f"QA-{suffix}", "name": "QA workstation", "location": "QA lab",
    "category_id": category["id"],
}, expected=201)
call(f"/api/v1/assets/{asset['id']}/assignments", token=token, data={"assignee_id": user["id"]}, expected=201)
deadline = time.monotonic() + 35
while time.monotonic() < deadline:
    inbox = call("/api/v1/notifications", token=token)
    if any(item["asset_id"] == asset["id"] and item["kind"] == "asset.assigned" for item in inbox):
        print("Frontend, proxied authentication, inventory assignment, and asynchronous inbox delivery passed")
        break
    time.sleep(1)
else:
    raise RuntimeError("The worker did not deliver the assignment notification in time")

for _ in range(18):
    call("/api/v1/auth/login", data={"email": email, "password": "incorrect"}, expected=401)
call("/api/v1/auth/login", data=credentials, expected=429)
print("Redis-backed authentication rate limit passed")
