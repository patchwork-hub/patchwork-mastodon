"""Additional isolated checks using the gem's own rehearsal scripts."""

import contextlib
import json
import runpy
import secrets
import socket
import subprocess as sp
import sys
import time
from pathlib import Path

modes = [
    "search",
    "opensearch",
    "elastic8",
    "rehearsal",
    "live",
    "federation",
    "pending",
]
if len(sys.argv) != 2 or sys.argv[1] not in modes:
    sys.exit("Choose one of " + ", ".join(modes))
qa = runpy.run_path("qa/scripts/run")
run, base, d = (qa[k] for k in ("run", "base", "d"))
g = qa["gemdir"]() / "script"
mode = sys.argv[1]
# Never attach to a service started by another checkout.
ports = {
    "search": [16486, 19201, 19301],
    "elastic8": [16486, 19201],
    "opensearch": [16486, 19201],
    "live": [16487, 3147, 19201],
    "rehearsal": [16487, 3147],
    "federation": [16488, 3148, 3149, 19443],
}
for port in ports.get(mode, []):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))
suffix = secrets.token_hex(4)
out = d / (mode + "-" + time.strftime("%Y%m%d-%H%M%S"))
out.mkdir(mode=0o700)
print(out, flush=True)
w = d / "site4"
stack = contextlib.ExitStack()


def child(name, port, args, env, cwd=w):
    log = stack.enter_context((out / (name + ".log")).open("wb"))
    proc = sp.Popen(
        args, env=env, cwd=cwd, stdout=log, stderr=log, start_new_session=True
    )

    def stop():
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=50)

    stack.callback(stop)
    if not port:
        return

    for _ in range(120):
        if proc.poll() is not None:
            break
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("Check " + name + ".log")


def environment(port, production=False):
    e = qa["environ"](2)
    name = "nm" + suffix + ("" if production else "_test")
    run("createdb", name, env=e)
    red = f"redis://127.0.0.1:{port}/1"
    child(
        "redis",
        port,
        [
            "redis-server",
            "--bind",
            "127.0.0.1",
            "--port",
            str(port),
            "--dir",
            out,
            "--save",
            "",
        ],
        base,
    )
    e.update(
        DB_NAME=name.removesuffix("_test"),
        ES_PREFIX=name,
        ES_ENABLED="true",
        REDIS_PORT=str(port),
        REDIS_URL=red,
        SIDEKIQ_REDIS_URL=red,
        CACHE_REDIS_URL=red,
        DATABASE_URL=e["DATABASE_URL"].replace("nmhost_test", name),
    )
    e.pop("REPLICA_DATABASE_URL")
    if production:
        e.update(
            RAILS_ENV="production",
            NODE_ENV="production",
            SMTP_DELIVERY_METHOD="test",
            SMOKE_ENVIRONMENT="staging",
            LOCAL_HTTPS="true",
            PAPERCLIP_ROOT_PATH=str(out / "media"),
        )
        for key in "SECRET_KEY_BASE ACTIVE_RECORD_ENCRYPTION_PRIMARY_KEY ACTIVE_RECORD_ENCRYPTION_DETERMINISTIC_KEY ACTIVE_RECORD_ENCRYPTION_KEY_DERIVATION_SALT".split():
            e[key] = secrets.token_hex(32)
    return e


def execute(e, *args):
    run(
        "bundle",
        "exec",
        *args,
        cwd=w if e["RAILS_ENV"] == "production" else Path.cwd(),
        env=e,
    )


def container(kind):
    from urllib.request import build_opener, ProxyHandler

    urlopen = build_opener(ProxyHandler({})).open

    settings = ["discovery.type=single-node"]
    if kind == "elastic8":
        image = "docker.elastic.co/elasticsearch/elasticsearch:8.19.2"
        settings += [
            "xpack.security.enabled=false",
            "ingest.geoip.downloader.enabled=false",
            "ES_JAVA_OPTS=-Xms512m -Xmx512m",
        ]
    else:
        image = "opensearchproject/opensearch:2"
        settings += [
            "DISABLE_INSTALL_DEMO_CONFIG=true",
            "DISABLE_SECURITY_PLUGIN=true",
            "OPENSEARCH_JAVA_OPTS=-Xms512m -Xmx512m",
        ]
    cid = qa["capture"](
        "docker",
        "run",
        "--rm",
        "--detach",
        "--publish",
        "127.0.0.1:19201:9200",
        *[v for pair in (["-e", k] for k in settings) for v in pair],
        image,
    )
    stack.callback(sp.run, ["docker", "stop", cid])
    for _ in range(60):
        try:
            with urlopen(
                "http://127.0.0.1:19201/_cluster/health?wait_for_status=yellow&timeout=2s",
                timeout=4,
            ) as r:
                if json.load(r)["status"] in ["yellow", "green"]:
                    (out / "backend.json").write_bytes(
                        urlopen("http://127.0.0.1:19201/", timeout=5).read()
                    )
                    return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError("Search server did not become ready")


def search():
    e = environment(16486)
    if mode in ("opensearch", "elastic8"):
        container(mode)
    else:
        conf = out / "conf"
        conf.mkdir()
        import shutil

        for f in ["jvm.options", "log4j2.properties"]:
            shutil.copy(d / "esconf" / f, conf / f)
        (conf / "jvm.options.d").mkdir()
        (conf / "elasticsearch.yml").write_text(
            (d / "esconf/elasticsearch.yml")
            .read_text()
            .replace("19200", "19201")
            .replace("19300", "19301")
            .replace(str(d) + "/es", str(out) + "/es")
        )
        child(
            "es",
            19201,
            ["elasticsearch"],
            dict(
                base,
                ES_PATH_CONF=str(conf),
                ES_JAVA_HOME="/opt/homebrew/opt/openjdk@21",
                ES_JAVA_OPTS="-Xms256m -Xmx384m -XX:ActiveProcessorCount=2",
            ),
        )
    e["ES_PORT"] = "19201"
    execute(e, "rails", "db:prepare")
    for phase in ["seed", "query", "recheck"]:
        if phase != "seed":
            execute(
                e,
                "bin/tootctl",
                "search",
                "deploy",
                *(["--reset-chewy"] if phase == "recheck" else []),
            )
        execute(e, "rails", "runner", g / "upgrade/search_smoke.rb", phase, out)
    run(
        "ruby",
        "-rjson",
        "-r" + str(g / "upgrade/search_check.rb"),
        "-e",
        "errors=SearchCheck.records(JSON.parse(File.read(ARGV.first))); puts errors.map(&:message); exit errors.empty?",
        out / "search.json",
    )


def rehearsal():
    e = environment(16487, True)
    if mode == "live":
        container("opensearch")
        e["ES_PORT"] = "19201"
    domain = "127.0.0.1:3147"
    e.update(
        LOCAL_DOMAIN=domain,
        WEB_DOMAIN=domain,
        PORT="3147",
        RAILS_SERVE_STATIC_FILES="true",
        CAMFED_OAUTH_APP_ID="1",
        CAMFED_PLACEHOLDER_EMAIL_DOMAIN="members.invalid",
        CAMFED_PENDING_ROLE="Newsmast smoke checks pending",
        VIDEO_LOCAL_TIMELINE_ENABLED="true",
        VIDEO_LOCAL_TIMELINE_URL_PREFIXES="https://video.invalid",
        COGNITO_REGION="ci-only",
        COGNITO_USER_POOL_ID="ci-only",
        COGNITO_APP_CLIENT_IDS="ci-only",
    )
    for k in ["GHOST_WEBHOOK_SECRET", "WP_WEBHOOK_TOKEN", "COMMUNITY_HMAC_SECRET"]:
        e[k] = secrets.token_hex(32)
    execute(e, "rails", "db:prepare")
    execute(e, "bin/tootctl", "search", "deploy")
    scripts = g / "staging"
    execute(
        e, "rails", "runner", scripts / "deployed_revision.rb", out / "revision.json"
    )
    child(
        "web",
        3147,
        [
            "bundle",
            "exec",
            "puma",
            "-C",
            "-",
            "-t",
            "2:4",
            "-b",
            "tcp://127.0.0.1:3147",
        ],
        e,
    )
    child(
        "jobs",
        None,
        ["bundle", "exec", "sidekiq", "-c", "3", "-C", "config/sidekiq.yml"],
        e,
    )
    execute(
        e,
        "rails",
        "runner",
        scripts / "smoke_accounts.rb",
        "create",
        out / "accounts.json",
        domain,
        "live-api",
    )
    (out / "deployment.json").write_text(
        json.dumps(
            dict(
                environment="rehearsal",
                url="http://" + domain,
                mastodon_version="4.7.7",
            )
        )
    )
    codes = []
    try:
        for suite in ["smoke", "api"]:
            codes.append(
                sp.run(
                    [
                        "ruby",
                        scripts / f"run_{suite}_checks.rb",
                        "--deployment",
                        out / "deployment.json",
                        "--revision",
                        out / "revision.json",
                        "--accounts",
                        out / "accounts.json",
                        "--out",
                        out,
                    ],
                    env=e,
                ).returncode
            )
    finally:
        execute(
            e,
            "rails",
            "runner",
            scripts / "smoke_accounts.rb",
            "remove",
            out / "accounts.json",
            domain,
            "live-api",
        )
    sys.exit(int(any(codes)))


def pending():
    files = []
    for src, reason in [
        ("models/media_attachment", "HEIF temporarily disabled"),
        ("lib/activitypub/object_integrity_proof", "waiting for ubuntu-26.04 runners"),
    ]:
        dest = out / (Path(src).name + "_spec.rb")
        dest.write_text(
            Path(f"spec/{src}_spec.rb")
            .read_text()
            .replace(", skip: '" + reason + "'", "")
        )
        files.append(dest)
    qa["host"](
        *files,
        "-e",
        "MediaAttachment avif",
        "-e",
        "MediaAttachment heic",
        "-e",
        "verify_mldsa44_jcs_2024",
        "--format",
        "progress",
        "--format",
        "json",
        "--out",
        out / "pending.json",
    )


def federation():
    # Use the gem's two-host rehearsal with private names and unprivileged
    # loopback ports. Preserve the HTTPS authority and the original assertions.
    import shutil

    e = environment(16488, True)
    for k in [
        "DATABASE_URL",
        "REDIS_URL",
        "SIDEKIQ_REDIS_URL",
        "CACHE_REDIS_URL",
        "REDIS_PORT",
    ]:
        e.pop(k)
    e.update(
        HOME_REDIS_URL="redis://127.0.0.1:16488/1",
        AWAY_REDIS_URL="redis://127.0.0.1:16488/2",
    )
    scripts = out / "federation"
    shutil.copytree(g / "federation", scripts)
    (out / "staging").symlink_to(g / "staging")
    names = scripts / "resolve_names.rb"
    names.write_text(
        names.read_text()
        + """
require 'socket'
module LoopbackTestPort
  def pack_sockaddr_in(port, address)
    super(address == '127.0.0.1' && port.to_i == 443 ? 19443 : port, address)
  end
end
Socket.singleton_class.prepend(LoopbackTestPort)
"""
    )
    server = scripts / "servers.sh"
    s = (
        server.read_text()
        .replace('listen="$2:443"', 'listen="$2:19443"')
        .replace("3101", "3148")
        .replace("3102", "3149")
    )
    s = s.replace("DB_NAME=federation_$name", f"DB_NAME=nm{suffix}_$name").replace(
        "bundle exec sidekiq >", "bundle exec sidekiq -c 3 >"
    )
    s = s.replace(
        '--resolve "$name.test:443:$address"',
        '--connect-to "$name.test:443:$address:19443"',
    )
    server.write_text(s)
    check = scripts / "run_federation_checks.rb"
    check.write_text(
        check.read_text()
        .replace(
            "Net::HTTP.new(url.host, url.port, nil)",
            "Net::HTTP.new(url.host, 19443, nil)",
        )
        .replace(
            "http.send_request(verb, path, body, headers)",
            'http.send_request(verb, path, body, headers.merge("Host" => url.host))',
        )
    )
    work = out / "pair"
    try:
        run(
            "bash",
            server,
            "start",
            "--address",
            "127.0.0.1",
            "--host",
            w,
            "--dir",
            work,
            env=e,
        )
        run("ruby", check, "--servers", work / "servers.json", "--out", out, env=e)
    finally:
        run("bash", server, "stop", "--dir", work, env=e)


with stack:
    if mode in ("search", "elastic8", "opensearch"):
        search()
    elif mode in ("rehearsal", "live"):
        rehearsal()
    elif mode == "pending":
        pending()
    else:
        federation()
