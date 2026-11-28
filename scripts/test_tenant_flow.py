import urllib.request
import json

def test():
    try:
        req = urllib.request.Request(
            'http://localhost:8000/api/v1/auth/login',
            data=json.dumps({'email': 'orgadmin@cyberrisk.local', 'password': 'AdminPass123!'}).encode(),
            headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
            print("LOGIN SUCCESS:")
            print("Token:", data.get("access_token")[:20] + "...")
            user = data.get("user")
            print("User:", user)
            token = data.get("access_token")

        # Now test listing tenant users
        req2 = urllib.request.Request(
            'http://localhost:8000/api/v1/tenants/default/users',
            headers={'Authorization': f'Bearer {token}', 'X-Tenant-ID': 'default'}
        )
        with urllib.request.urlopen(req2) as resp2:
            print("TENANT USERS RESPONSE:")
            print(json.loads(resp2.read().decode()))

    except Exception as e:
        print("ERROR:", e)

if __name__ == "__main__":
    test()
