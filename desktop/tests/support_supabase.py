"""A tiny pretend Supabase server for tests: accounts plus the movies table, per user."""
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, unquote, urlparse


class MockSupabase:
    def __init__(self):
        self.users = []           # {"id", "email", "password"}
        self.movies = []          # {"user_id", "title_key", "movie"}
        self.offline = False
        self.confirm_email = False
        self.calls = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, body=None):
                payload = b"" if body is None else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                if status != 204:
                    self.wfile.write(payload)

            def _handle(self, method):
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length)) if length else None
                owner.calls.append(f"{method} {parsed.path}")
                bearer = (self.headers.get("Authorization") or "").replace("Bearer ", "")
                user = next((u for u in owner.users if "tok-" + u["id"] == bearer), None)
                path = parsed.path

                if path == "/auth/v1/signup":
                    if any(u["email"] == body["email"] for u in owner.users):
                        return self._send(422, {"msg": "User already registered"})
                    if len(body["password"]) < 6:
                        return self._send(422, {"msg": "Password should be at least 6 characters."})
                    account = {"id": str(uuid.uuid4()), "email": body["email"], "password": body["password"]}
                    owner.users.append(account)
                    if owner.confirm_email:
                        return self._send(200, {"id": account["id"], "email": account["email"]})
                    return self._send(200, {"access_token": "tok-" + account["id"], "user": {"id": account["id"], "email": account["email"]}})

                if path == "/auth/v1/token":
                    account = next((u for u in owner.users if u["email"] == body["email"] and u["password"] == body["password"]), None)
                    if not account:
                        return self._send(400, {"error_description": "Invalid login credentials"})
                    return self._send(200, {"access_token": "tok-" + account["id"], "user": {"id": account["id"], "email": account["email"]}})

                if path == "/rest/v1/movies":
                    if not user:
                        return self._send(401, {"message": "JWT expired"})
                    mine = [r for r in owner.movies if r["user_id"] == user["id"]]
                    if method == "GET":
                        offset = int(query.get("offset", ["0"])[0])
                        limit = int(query.get("limit", ["1000"])[0])
                        rows = sorted(mine, key=lambda r: r["title_key"])[offset:offset + limit]
                        return self._send(200, [{"title_key": r["title_key"], "movie": r["movie"]} for r in rows])
                    if method == "POST":
                        if body["user_id"] != user["id"]:
                            return self._send(403, {"message": "new row violates row-level security policy"})
                        owner.movies = [r for r in owner.movies if not (r["user_id"] == user["id"] and r["title_key"] == body["title_key"])]
                        owner.movies.append({"user_id": body["user_id"], "title_key": body["title_key"], "movie": body["movie"]})
                        return self._send(201)
                    if method == "DELETE":
                        key = unquote(query["title_key"][0])[3:]
                        owner.movies = [r for r in owner.movies if not (r["user_id"] == user["id"] and r["title_key"] == key)]
                        return self._send(204)

                self._send(404, {"message": "not mocked " + path})

            def do_GET(self): self._handle("GET")
            def do_POST(self): self._handle("POST")
            def do_DELETE(self): self._handle("DELETE")

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def titles(self, email):
        user = next(u for u in self.users if u["email"] == email)
        return sorted(r["title_key"] for r in self.movies if r["user_id"] == user["id"])
