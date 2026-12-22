"""Execute a complete HTTP demonstration against a running local API."""

import json
import os
from getpass import getpass

import httpx


def main():
    """Print actual API responses without exposing the access token or password."""
    password = os.getenv("DEMO_ADMIN_PASSWORD") or getpass("Admin password: ")
    username = os.getenv("DEMO_ADMIN_USERNAME", "admin")
    results = []

    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10, trust_env=False) as client:
        def send(method, path, expected, *, body=None, headers=None, params=None):
            response = client.request(method, path, json=body, headers=headers, params=params)
            result = response.json() if response.content else None
            visible = result
            if isinstance(result, dict) and "access_token" in result:
                visible = {**result, "access_token": "[redacted]"}
            results.append({"method": method, "path": str(response.request.url.path),
                            "status": response.status_code, "response": visible})
            assert response.status_code == expected, (method, path, response.text)
            return result

        login = send("POST", "/login", 200, body={"username": username, "password": password})
        headers = {"Authorization": "Bearer " + login["access_token"]}
        event_body = {"title": "Python Workshop", "description": "Learn FastAPI and PostgreSQL",
                      "date": "2027-02-20", "location": "Lahore", "max_capacity": 2}
        event = send("POST", "/events", 201, body=event_body, headers=headers)
        event_path = f"/events/{event['id']}"
        attendees_path = event_path + "/registrations"
        send("GET", "/events", 200, params={"title": "python", "date": "2027-02-20",
                                            "skip": 0, "limit": 10})
        send("GET", event_path, 200)
        send("PUT", event_path, 200, body={**event_body, "description": "Updated workshop"},
             headers=headers)
        ali = {"name": "Ali Khan", "email": "ali@example.com"}
        sara = {"name": "Sara Ahmed", "email": "sara@example.com"}
        ahmed = {"name": "Ahmed", "email": "ahmed@example.com"}
        registration = send("POST", attendees_path, 201, body=ali)
        send("POST", attendees_path, 409, body=ali)
        send("POST", attendees_path, 201, body=sara)
        send("POST", attendees_path, 409, body=ahmed)
        send("GET", attendees_path, 200, headers=headers, params={"skip": 0, "limit": 10})
        send("DELETE", f"/registrations/{registration['id']}", 204, headers=headers)
        send("POST", attendees_path, 201, body=ahmed)
        send("DELETE", event_path, 204, headers=headers)
        send("GET", event_path, 404)
        send("POST", "/events", 422, body={**event_body, "title": ""}, headers=headers)
        send("POST", "/events", 401, body=event_body)
        send("POST", event_path + "/registrations", 404, body=ali)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
