from urllib.request import (
    Request,
    build_opener,
    HTTPSHandler,
    ProxyHandler,
    HTTPRedirectHandler,
)
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from pathlib import Path
import time, ssl, json, sys

d = Path(__file__).resolve().parents[1] / ".local"


class Local(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


client = build_opener(
    ProxyHandler({}),
    Local(),
    HTTPSHandler(context=ssl.create_default_context(cafile=d / "tls.crt")),
)


def api(i, name):
    assert i in (0, 1, 4)
    token = (d / f"auth{i}" / (name + ".token")).read_text()

    def call(path, method="GET", **data):
        req = Request(
            f"https://127.0.0.1:{3100 + i}/api/" + path,
            method=method,
            headers={
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            },
            data=json.dumps(data).encode() if data else None,
        )
        try:
            with client.open(req, timeout=45) as res:
                return json.loads(res.read() or "{}")
        except HTTPError as exc:
            raise RuntimeError(
                f"{method} {path.split('?')[0]} HTTP {exc.code}"
            ) from None

    return call


def wait(label, fn):
    for _ in range(60):
        if fn():
            print("PASS", label, flush=True)
            return
        time.sleep(2)
    raise RuntimeError("Timeout " + label)


def lookup(c, user):
    name, domain = user.split("@")
    url = f"https://{domain}/users/{name}"
    r = c("v2/search?" + urlencode(dict(q=url, resolve="true", type="accounts")))[
        "accounts"
    ]
    return next((a["id"] for a in r if a["acct"] == user), None)


def me(c):
    return c("v1/accounts/verify_credentials")["id"]


def post(c, text, **kwargs):
    return c("v1/statuses", "POST", status=text, **kwargs)["id"]


def fed():
    a, b = api(0, "alice"), api(1, "bob")
    aid = lookup(b, "alice@127.0.0.1:3100")
    assert aid, "WebFinger did not resolve Alice"
    print("PASS remote discovery", flush=True)
    path = "v1/accounts/" + aid
    b(path + "/follow", "POST")
    wait(
        "cross-instance follow",
        lambda: b("v1/accounts/relationships?id[]=" + aid)[0]["following"],
    )
    marker = "FederationQA" + str(time.time_ns())
    local_marker = "LocalQA" + str(time.time_ns())
    local_id = post(a, local_marker, local_only=True)
    assert a("v1/statuses/" + local_id)["local_only"]
    sid = post(a, marker)

    def remote():
        return next((s for s in b("v1/timelines/home") if marker in s["content"]), None)

    try:
        wait("delivery", remote)
        rid = remote()["id"]
        b("v1/statuses/" + rid + "/favourite", "POST")
        wait("favourite", lambda: a("v1/statuses/" + sid)["favourites_count"])
        reply = post(b, "@alice@127.0.0.1:3100 ReplyQA", in_reply_to_id=rid)
        try:
            wait(
                "remote reply",
                lambda: any(
                    "ReplyQA" in r["content"]
                    for r in a("v1/statuses/" + sid + "/context")["descendants"]
                ),
            )
        finally:
            b("v1/statuses/" + reply, "DELETE")
        a("v1/statuses/" + sid, "PUT", status=marker + " edited")
        wait("edit", lambda: "edited" in remote()["content"])
        assert all(local_marker not in s["content"] for s in b("v1/timelines/home"))
        print("PASS local-only absent on peer during delivery check")
    finally:
        a("v1/statuses/" + local_id, "DELETE")
        a("v1/statuses/" + sid, "DELETE")
    wait("deletion", lambda: not remote())


def flows():
    a, b = api(4, "alice"), api(4, "bob")
    aid = me(a)
    path = "v1/accounts/" + aid
    assert b(path + "/follow", "POST")["following"]
    print("PASS follow")
    marker = "Loopqa" + str(time.time_ns())
    sid = post(a, marker + " #qa")
    p = "v1/statuses/" + sid
    try:
        for verb, key in [
            ("favourite", "favourited"),
            ("bookmark", "bookmarked"),
            ("reblog", "reblog"),
        ]:
            assert b(p + "/" + verb, "POST")[key]
            b(p + "/un" + verb, "POST")
            print("PASS", verb)
        reply = post(b, "QA reply", in_reply_to_id=sid)
        assert b("v1/statuses/" + reply)["in_reply_to_id"] == sid
        b("v1/statuses/" + reply, "DELETE")
        print("PASS reply")
        a(p, "PUT", status=marker + " edited")
        assert "edited" in a(p)["content"]
        print("PASS edit")
        wait(
            "Elasticsearch status search",
            lambda: any(
                x["id"] == sid
                for x in a("v2/search?q=" + marker + "&type=statuses")["statuses"]
            ),
        )
    finally:
        a(p, "DELETE")


def gem():
    a, b = api(4, "alice"), api(4, "bob")
    p = "v1/patchwork/alttext_settings"
    before = a(p)["data"]
    try:
        a(p + "/alttext", "POST", enabled=not before)
        assert a(p)["data"] is (not before)
        print("PASS alt text settings")
    finally:
        a(p + "/alttext", "POST", enabled=before)
    sid = post(a, "Reaction test")
    try:
        r = "v1/patchwork/statuses/" + sid + "/reactions/" + quote("👍")
        b(r, "PUT")
        b(r, "DELETE")
        print("PASS reaction add/remove")
    finally:
        a("v1/statuses/" + sid, "DELETE")


# Social workflows
def social():
    a, b, c = api(4, "alice"), api(4, "bob"), api(4, "charlie")
    aid, cid = me(a), me(c)
    assert a("v1/accounts/" + cid + "/follow", "POST")["requested"]
    try:
        assert c("v1/follow_requests/" + aid + "/authorize", "POST")["followed_by"]
        print("PASS private follow request and approval")
    finally:
        a("v1/accounts/" + cid + "/unfollow", "POST")
    user = "v1/accounts/" + aid
    b(user + "/follow", "POST")
    temp = b("v1/lists", "POST", title="QA " + str(time.time_ns()))["id"]
    try:
        b("v1/lists/" + temp + "/accounts", "POST", account_ids=[aid])
        assert aid in [x["id"] for x in b("v1/lists/" + temp + "/accounts")]
        print("PASS private list and membership")
    finally:
        b("v1/lists/" + temp, "DELETE")
    sid = post(a, "QA poll", poll={"options": ["A", "B"], "expires_in": 3600})
    try:
        poll = b("v1/statuses/" + sid)["poll"]
        assert b("v1/polls/" + poll["id"] + "/votes", "POST", choices=[0])["voted"]
        print("PASS poll vote")
    finally:
        a("v1/statuses/" + sid, "DELETE")
    sid = post(a, "@bob QA direct message", visibility="direct")
    try:
        assert b("v1/statuses/" + sid)["visibility"] == "direct"
        try:
            c("v1/statuses/" + sid)
        except RuntimeError as exc:
            assert "HTTP 404" in str(exc)
        else:
            raise AssertionError("Unmentioned user could see direct post")
        print("PASS direct visibility")
    finally:
        a("v1/statuses/" + sid, "DELETE")
    for op, key in [("mute", "muting"), ("block", "blocking")]:
        try:
            assert a("v1/accounts/" + cid + "/" + op, "POST")[key]
        finally:
            assert not a("v1/accounts/" + cid + "/un" + op, "POST")[key]
        print("PASS", op, "and undo")


if __name__ == "__main__":
    {"fed": fed, "flows": flows, "gem": gem, "social": social}[sys.argv[1]]()
