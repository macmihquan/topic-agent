"""Kiểm thử với website, RSS và AI giả lập. Không cần mạng hay API key thật."""
import csv
import json
import threading
import time
import tomllib
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import agent
import wizard

NOW = time.time()


def rss(items):
    body = "".join(f"<item><title>{t}</title><link>{u}</link><description>{d}</description>"
                   f"<pubDate>{formatdate(NOW - h * 3600)}</pubDate></item>" for t, u, d, h in items)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'


FEED = rss([
    ("Cookies lead dessert orders in 2026 trend report", "https://n.test/cookies?utm_source=rss", "Cookies &lt;b&gt;lead&lt;/b&gt;", 5),
    ("Best stand mixer for sourdough bread", "https://n.test/mixer", "We compare mixers", 6),
    ("Best Stand Mixer for Sourdough Bread!", "https://other.test/copy", "same story", 6),
    ("Company names new chief revenue officer", "https://n.test/cro", "bakery packaging", 7),
    ("Old cake story", "https://n.test/old", "cake", 999),
])
HOME = """<html lang="en-US"><head><title>Test Bakes</title>
<meta name="description" content="Recipes and gear guides for people who bake bread at home.">
<link rel="alternate" type="application/rss+xml" href="/feed"></head><body>
<script>ignore_me()</script><h1>Sourdough for beginners</h1>
<a href="/about">About</a> <a href="/logo.png">Logo</a> <a href="https://www.amazon.com/dp/B0?tag=x-20">Mixer</a>
</body></html>"""


@pytest.fixture
def env(tmp_path, monkeypatch):
    state = {"calls": [], "fail": [], "bad_json": 0, "followups": 1, "root": tmp_path}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, text):
            self.send_response(code)
            self.end_headers()
            self.wfile.write(text.encode())

        def do_GET(self):
            base = f"http://{self.headers['Host']}"
            pages = {"/": HOME, "/blog": HOME, "/feed": FEED,
                     "/about": "<html><title>About</title><h2>Who we are</h2>We test baking gear.</html>",
                     "/how-to-store-sourdough-bread": "<html><title>Store bread</title>Keep it dry.</html>",
                     "/sitemap.xml": f"<sitemapindex><sitemap><loc>{base}/posts.xml</loc></sitemap></sitemapindex>",
                     "/posts.xml": f"<urlset><url><loc>{base}/how-to-store-sourdough-bread/</loc></url></urlset>"}
            path = self.path.split("?")[0].rstrip("/") or "/"
            self.reply(200, pages[path]) if path in pages else self.reply(404, "no")

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["calls"].append((self.path, dict(self.headers), body))
            if state["fail"]:
                return self.reply(state["fail"].pop(0), "error")
            anthropic = self.path.endswith("/messages")
            system = body["system"] if anthropic else body["messages"][0]["content"]
            user = body["messages"][-1]["content"]
            if '"profile"' in system:
                out = {"profile": {"niche": "home bread baking", "audience": "Home bakers in the US",
                                   "description": "Recipes and gear guides for home bread bakers.",
                                   "market": "US", "language": "English", "affiliate_program": "",
                                   "affiliate_products": ["stand mixers", "baking pans"],
                                   "preferred_formats": ["recipe", "how-to guide", "made-up format"],
                                   "summary_vi": "Website về làm bánh mì tại nhà."}}
            elif '"questions"' in system:
                state["followups"] -= 1
                out = {"questions": ["Độc giả chủ yếu là người mới hay đã có kinh nghiệm?"] if state["followups"] >= 0 else []}
            elif '"plan"' in system:
                out = {"plan": {"categories": ["Bread"], "topic_keywords": ["Cookie", "bread", "bakery", "bread"],
                                "buying_keywords": ["best", "mixer"], "exclude_keywords": ["chief revenue officer"],
                                "news_queries": ["home baking"], "subreddits": ["Breadit", "not a valid name!"]}}
            elif '"scores"' in system:
                items = json.loads(user.split("ITEMS\n", 1)[1])
                out = {"scores": [{"id": i["id"], "relevance": 1 if "officer" in i["title"] else 9,
                                   "affiliate": 8, "search": 8, "timeliness": 7, "reason": "ổn"} for i in items]}
            else:
                def idea(title, ids):
                    return {"title": title, "format": "buying guide", "keyword": "=stand mixer", "intent": "commercial",
                            "products": ["stand mixers"], "outline": ["What to look for"], "source_ids": ids}
                out = {"ideas": [idea("How to Choose a Mixer for Bread Dough", [1, 99]),
                                 idea("How to Store Sourdough Bread", [1]),
                                 idea("Idea With Invented Source", [77])]}
            text = json.dumps(out)
            if state["bad_json"]:
                state["bad_json"] -= 1
                text = "không phải json"
            self.reply(200, json.dumps({"content": [{"type": "text", "text": text}]} if anthropic
                                       else {"choices": [{"message": {"content": text}}]}))

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = state["base"] = f"http://127.0.0.1:{srv.server_port}"
    monkeypatch.setenv("AGENT_RETRY_SECONDS", "0")
    monkeypatch.setenv("TEST_KEY", "k")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(wizard, "NEWS_URL", base + "/feed?q={q}&hl={lang}-{country}")
    monkeypatch.setattr(wizard, "REDDIT_URL", base + "/missing/{name}")

    def settings(provider="openai"):
        (tmp_path / "settings.toml").write_text(
            f'[ai]\nprovider = "{provider}"\nmodel = "m"\napi_key_env = "TEST_KEY"\nbase_url = "{base}/v1"\n')

    def site(feed="/feed"):
        answers = {"niche": "baking", "description": "d", "audience": "a", "market": "US", "language": "English",
                   "affiliate_program": "Amazon", "affiliate_products": ["mixers"],
                   "preferred_formats": ["recipe"], "avoid": []}
        plan = {"categories": ["bread"], "topic": ["cookie", "bread", "bakery"], "buying": ["best", "mixer"],
                "exclude": ["chief revenue officer"]}
        sources = [{"name": "Good", "url": base + feed, "enabled": True},
                   {"name": "Broken", "url": base + "/missing", "enabled": True},
                   {"name": "Off", "url": base + "/feed?x=1", "enabled": False}]
        (tmp_path / "sites").mkdir(exist_ok=True)
        (tmp_path / "sites" / "t.toml").write_text(
            wizard.dump_site(wizard.assemble(base, answers, "en", [], plan, sources)), encoding="utf-8")

    def answer(*lines):
        script = iter(lines)
        monkeypatch.setattr("builtins.input", lambda _="": next(script))
        return script
    state.update(settings=settings, site=site, answer=answer)
    settings()
    yield state
    srv.shutdown()


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_full_run(env, provider):
    env["settings"](provider)
    env["site"]()
    report, fresh, picked, ideas, status = agent.run_site(env["root"], "t", now=NOW)
    assert (fresh, picked, ideas) == (3, 2, 1)  # bỏ tin trùng, tin cũ, tin lạc đề, ý tưởng trùng và bịa nguồn
    assert [s["name"] for s in status] == ["Good", "Broken"]  # nguồn đang tắt không được đọc
    text = report.read_text(encoding="utf-8")
    assert "How to Choose a Mixer for Bread Dough" in text
    assert "Idea With Invented Source" not in text and "How to Store Sourdough" not in text
    assert "utm_source" not in text and "404" in text and report.parent.name == "t"
    path, headers, _ = env["calls"][0]
    headers = {k.lower(): v for k, v in headers.items()}
    assert headers["authorization"] == "Bearer k"
    assert path == ("/v1/messages" if provider == "anthropic" else "/v1/chat/completions")
    rows = list(csv.reader((report.parent / "ideas.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 2 and rows[1][2] == "'=stand mixer"

    # Lần hai: không lặp tin, không gọi AI, không ghi đè báo cáo
    calls = len(env["calls"])
    second = agent.run_site(env["root"], "t", now=NOW)
    assert second[1:4] == (0, 0, 0) and second[0] != report and len(env["calls"]) == calls


def test_retry_then_success(env):
    env["site"]()
    env["fail"], env["bad_json"] = [429], 1
    assert agent.run_site(env["root"], "t", now=NOW)[3] == 1


def test_ai_failure_keeps_items_for_next_run(env):
    env["site"]()
    env["fail"] = [401]
    with pytest.raises(agent.AgentError, match="401"):
        agent.run_site(env["root"], "t", now=NOW)
    assert len(env["calls"]) == 1  # sai key thì không thử lại
    assert agent.run_site(env["root"], "t", now=NOW)[1] == 3


def test_no_ai_does_not_consume_items(env):
    env["site"]()
    assert agent.run_site(env["root"], "t", use_ai=False, now=NOW)[1:4] == (3, 1, 0)
    assert not env["calls"]
    assert agent.run_site(env["root"], "t", now=NOW)[1] == 3


def test_all_sources_down(env):
    env["site"](feed="/gone")
    with pytest.raises(agent.AgentError, match="Không đọc được nguồn nào"):
        agent.run_site(env["root"], "t", now=NOW)


def test_off_topic_is_capped():
    marks = {"relevance": 1, "affiliate": 10, "search": 10, "timeliness": 10}
    weights = {"relevance": 40, "affiliate": 30, "search": 20, "timeliness": 10}
    assert agent.final_score(marks, weights) == 2


def test_setup_reads_site_then_asks_only_what_is_missing(env, capsys):
    base = env["base"]
    script = env["answer"](
        "", "my shop", base,                       # URL: hai lần sai rồi mới đúng
        "",                                         # chủ đề cần tránh: bỏ qua
        f"{base}/blog, {base}/nothing",             # website cùng ngành
        "99", "2", "short", 'Guides for "serious" home bakers \\ beginners',  # sửa mục 2, lần đầu quá ngắn
        "",                                         # duyệt xong
        "Chủ yếu là người mới",                     # câu AI hỏi thêm
    )
    slug = wizard.run_wizard(env["root"])
    assert next(script, None) is None               # không hỏi thừa, không hỏi thiếu
    cfg = tomllib.loads((env["root"] / "sites" / f"{slug}.toml").read_text(encoding="utf-8"))
    site = cfg["site"]
    # Rút từ website: ngành, độc giả, sản phẩm, loại bài (bỏ giá trị AI bịa), Amazon từ link, sitemap
    assert site["niche"] == "home bread baking" and site["affiliate_program"] == "Amazon Associates"
    assert site["preferred_formats"] == ["recipe", "how-to guide"] and site["sitemap_url"].endswith("/sitemap.xml")
    assert site["description"] == 'Guides for "serious" home bakers \\ beginners'
    assert site["notes"] == ["Độc giả chủ yếu là người mới hay đã có kinh nghiệm? -> Chủ yếu là người mới"]
    assert cfg["keywords"]["topic"] == ["cookie", "bread", "bakery"]
    assert cfg["run"]["article_language"] == "English" and cfg["run"]["language_code"] == "en"
    assert {s["name"]: s["enabled"] for s in cfg["sources"]} == {
        base.removeprefix("http://"): True, "Google News: home baking": True, "Reddit r/Breadit": False}
    crawl = env["calls"][0][2]["messages"][-1]["content"]
    assert "Sourdough for beginners" in crawl and "We test baking gear" in crawl and "Keep it dry" in crawl
    assert "ignore_me" not in crawl and "logo.png" not in crawl
    out = capsys.readouterr().out
    assert "Đã đọc nội dung 3 trang" in out and "Website về làm bánh mì tại nhà" in out
    # Cấu hình vừa tạo chạy được ngay
    assert agent.run_site(env["root"], slug, now=NOW)[3] == 1


def test_setup_without_ai_or_reachable_site(env, monkeypatch):
    monkeypatch.delenv("TEST_KEY")
    script = env["answer"](
        "unreachable.invalid", "camping gear", "Gear guides for weekend campers and hikers.",
        "Weekend campers", "", "Klingon", "REI affiliate", "tents", "tents, stoves", "0", "3,4", "", "",
        "",                                         # duyệt xong
        "kl",                                       # mã ngôn ngữ lạ
        "tent, camping, hike", "r/camping")         # từ khóa và subreddit nhập tay
    slug = wizard.run_wizard(env["root"])
    assert next(script, None) is None
    cfg = tomllib.loads((env["root"] / "sites" / f"{slug}.toml").read_text(encoding="utf-8"))
    assert cfg["site"]["market"] == "US" and cfg["run"]["language_code"] == "kl"
    assert cfg["site"]["preferred_formats"] == ["product comparison", "buying guide"]
    assert cfg["keywords"]["topic"] == ["tent", "camping", "hike"] and "stoves" in cfg["keywords"]["buying"]
    assert [s["enabled"] for s in cfg["sources"]].count(True) >= 1
    assert agent.list_sites(env["root"]) == [slug] and not env["calls"]


def test_setup_asks_before_overwriting(env):
    env["site"]()
    (env["root"] / "sites" / "t.toml").rename(env["root"] / "sites" / "example-com.toml")
    env["answer"]("www.Example.com/", "k")
    assert wizard.run_wizard(env["root"]) is None
