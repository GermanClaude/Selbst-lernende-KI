import http.client

from assistant.app.server import AppServer


class F:
    def state(self):
        return {"ok": True}

    def custom_css(self):
        return ""


s = AppServer(lambda b: F(), port=0, token="t" * 30, hosts={"nova.example.com"})
s.start()
c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=5)
c.request("GET", "/api/state?t=falsch", headers={"Host": "nova.example.com", "X-Forwarded-For": "203.0.113.77"})
print(c.getresponse().status, s._fehlversuche)
s.stop()
