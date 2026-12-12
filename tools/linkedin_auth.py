"""Get a LinkedIn access token once (valid ~60 days). Run on your laptop:

    python tools/linkedin_auth.py <CLIENT_ID> <CLIENT_SECRET>

Your LinkedIn app needs the products "Share on LinkedIn" and "Sign In with LinkedIn using OpenID Connect",
and the redirect URL  http://localhost:8765/callback
"""
import http.server
import sys
import urllib.parse
import webbrowser

import requests

REDIRECT = "http://localhost:8765/callback"
SCOPES = "openid profile w_member_social"


def main(client_id, client_secret):
    url = "https://www.linkedin.com/oauth/v2/authorization?" + urllib.parse.urlencode(
        {"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "scope": SCOPES, "state": "agent"})
    code = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            code["v"] = q.get("code", [""])[0]
            self.send_response(200); self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal.")

        def log_message(self, *a):
            pass

    print("Opening LinkedIn login in your browser...\n", url)
    webbrowser.open(url)
    http.server.HTTPServer(("localhost", 8765), H).handle_request()
    tok = requests.post("https://www.linkedin.com/oauth/v2/accessToken", data={
        "grant_type": "authorization_code", "code": code["v"], "redirect_uri": REDIRECT,
        "client_id": client_id, "client_secret": client_secret}, timeout=30).json()
    if "access_token" not in tok:
        sys.exit(f"Failed: {tok}")
    me = requests.get("https://api.linkedin.com/v2/userinfo",
                      headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=30).json()
    print("\nAdd these as GitHub secrets (repo → Settings → Secrets and variables → Actions):\n")
    print("LINKEDIN_ACCESS_TOKEN =", tok["access_token"])
    print("LINKEDIN_PERSON_URN   =", f"urn:li:person:{me['sub']}")
    print(f"\nToken expires in about {tok.get('expires_in', 0) // 86400} days.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
