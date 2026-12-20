"""GitHub-Werkzeug (Recht 'github'): nur ueber die Schnittstelle, Schreiben nur nach Freigabe. GitHub ist eine Attrappe."""
import base64
import time

import pytest

import github_repo as GH
from conftest import A, make_agent, make_project, make_task

TOKEN = "github_pat_SECRET123"


class Resp:
    def __init__(self, body=None, status=200):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError
        return self._body


class Hub:
    """Einfache GitHub-Attrappe: Zweige, Dateien, Pruefstatus, Pull Requests."""

    def __init__(self, monkeypatch, default="main"):
        self.default, self.calls = default, []
        self.branches = {default: "sha-base"}
        self.files = {("main", "README.md"): "hello"}
        self.pr_sha = "sha-pr"
        self.checks = [{"name": "tests", "status": "completed", "conclusion": "success"}]
        self.head_repo = "abi/app"
        self.pr_base = "main"
        for m in ("get", "put", "post"):
            monkeypatch.setattr(GH.requests, m, self._h(m))

    def _h(self, method):
        def h(url, **kw):
            self.calls.append((method, url, kw))
            assert kw.get("allow_redirects") is False
            assert url.startswith("https://api.github.com/repos/abi/app")
            path = url[len("https://api.github.com/repos/abi/app"):]
            if method == "get" and path == "":
                return Resp({"default_branch": self.default})
            if method == "get" and path.startswith("/git/ref/heads/"):
                b = path.split("/git/ref/heads/")[1]
                return Resp({"object": {"sha": self.branches[b]}}) if b in self.branches else Resp({"message": "Not Found"}, 404)
            if method == "post" and path == "/git/refs":
                self.branches[kw["json"]["ref"].split("refs/heads/")[1]] = kw["json"]["sha"]
                return Resp({}, 201)
            if method == "get" and path == "/branches":
                return Resp([{"name": b} for b in self.branches])
            if method == "get" and path.startswith("/contents/"):
                p = path[len("/contents/"):]
                ref = (kw.get("params") or {}).get("ref") or self.default
                if p == "":
                    return Resp([{"type": "file", "path": "README.md", "size": 5}, {"type": "dir", "path": "docs"}])
                if (ref, p) in self.files:
                    txt = self.files[(ref, p)]
                    return Resp({"type": "file", "size": len(txt), "sha": "old-" + p, "content": base64.b64encode(txt.encode()).decode()})
                return Resp({"message": "Not Found"}, 404)
            if method == "put" and path.startswith("/contents/"):
                self.files[(kw["json"]["branch"], path[len("/contents/"):])] = base64.b64decode(kw["json"]["content"]).decode()
                return Resp({"commit": {"html_url": "https://github.com/abi/app/commit/abc"}}, 201)
            if method == "get" and path.endswith("/check-runs"):
                return Resp({"check_runs": self.checks})
            if method == "post" and path == "/pulls":
                return Resp({"number": 7, "html_url": "https://github.com/abi/app/pull/7"}, 201)
            if method == "get" and path == "/pulls/7":
                return Resp({"title": "Fix", "state": "open", "head": {"ref": "hyperstead/x", "sha": self.pr_sha, "repo": {"full_name": self.head_repo}},
                             "base": {"ref": self.pr_base},
                             "html_url": "https://github.com/abi/app/pull/7"})
            if method == "put" and path == "/pulls/7/merge":
                self.merged = kw["json"]
                return Resp({"merged": True, "message": "ok"})
            raise AssertionError(f"unexpected call {method} {url}")
        return h


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("GITHUB_DEV_TOKEN", TOKEN)
    monkeypatch.setenv("GITHUB_DEV_REPO", "abi/app")
    return monkeypatch


def setup(pid_name="Softwarefirma"):
    pid = make_project(pid_name)
    aid = make_agent(pid, "CTO", github=True, write_files=True)
    return pid, aid, make_task(pid, aid, status="running")


def decide(client, apid, tid):
    A.set_task(tid, "waiting_approval", "Warte.")
    assert client.post(f"/api/approvals/{apid}", json={"decision": "approve"}).status_code == 200
    for _ in range(150):
        t = A.q1("SELECT * FROM tasks WHERE id=?", (tid,))
        if t["status"] == "done":
            return t
        time.sleep(0.02)
    return t


def test_paths_and_branches():
    for bad in ("", "../x", "a/../b", "a//b", "a\\b", ".git/config", "x/.git/y", "~/a"):
        with pytest.raises(GH.GhError):
            GH.clean_path(bad)
    with pytest.raises(GH.GhError):
        GH.clean_path(".github/workflows/ci.yml", write=True)
    assert GH.clean_path(".github/workflows/ci.yml") == ".github/workflows/ci.yml"  # lesen darf man
    for bad in ("main", "master", "a..b", "a//b", "x.lock", "-x", "a b", "", "feature/x", "other-hyperstead/x"):
        with pytest.raises(GH.GhError):
            GH.clean_branch(bad, write=True)
    assert GH.clean_branch("hyperstead/login-fix", write=True) == "hyperstead/login-fix"


def test_doc_needs_permission_token_and_repo(monkeypatch):
    monkeypatch.delenv("GITHUB_DEV_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_DEV_REPO", raising=False)
    on = dict(A.DEFAULT_PERMS, github=True)
    assert A.github_doc(on) == ""
    monkeypatch.setenv("GITHUB_DEV_TOKEN", TOKEN)
    monkeypatch.setenv("GITHUB_DEV_REPO", "../evil/repo")  # ungueltig
    assert A.github_doc(on) == ""
    monkeypatch.setenv("GITHUB_DEV_REPO", "abi/app")
    assert '"tool": "github"' in A.github_doc(on) and A.github_doc(A.DEFAULT_PERMS) == ""
    assert "github" not in A.RECRUIT_PERMS  # angeworbene Mitarbeiter bekommen es nie von selbst


def test_keys_are_registered_in_the_key_store():
    assert "GITHUB_DEV_TOKEN" in A.KS.NAMES and "GITHUB_DEV_REPO" in A.KS.NAMES


def test_read_ops_run_at_once_and_never_leak_the_token(env, tmp_path):
    hub = Hub(env)
    pid, aid, tid = setup()
    assert "file README.md" in A.github_tool({"op": "files"}, pid, aid, tid)
    assert A.github_tool({"op": "read", "path": "README.md"}, pid, aid, tid) == "hello"
    assert "feature" not in A.github_tool({"op": "branches"}, pid, aid, tid) and "main" in A.github_tool({"op": "branches"}, pid, aid, tid)
    assert "tests: completed / success" in A.github_tool({"op": "ci", "ref": "main"}, pid, aid, tid)
    assert "Saved to work/github/README.md" in A.github_tool({"op": "get", "path": "README.md"}, pid, aid, tid)
    assert (A.proj_dir(pid) / "work" / "github" / "README.md").read_text() == "hello"
    assert A.github_tool({"op": "read", "path": "../.env"}, pid, aid, tid).startswith("ERROR")
    assert all(c[0] == "get" for c in hub.calls)  # Lesen schreibt nie
    # Fehlermeldungen enthalten nie das Token
    env.setattr(GH.requests, "get", lambda url, **kw: Resp({"message": f"bad {TOKEN}"}, 401))
    out = A.github_tool({"op": "files"}, pid, aid, tid)
    assert out.startswith("ERROR") and TOKEN not in out and "invalid" in out


def test_push_needs_approval_then_goes_to_a_new_feature_branch(env, client):
    hub = Hub(env)
    pid, aid, tid = setup()
    f = A.proj_dir(pid) / "work" / "app.py"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("print('hi')\n")
    call = {"op": "push", "branch": "hyperstead/hi", "message": "Add app", "files": [{"from": "work/app.py", "to": "src/app.py"}]}
    msg = A.github_tool(call, pid, aid, tid)
    assert "approval" in msg and not [c for c in hub.calls if c[0] in ("put", "post")]  # vor der Freigabe wird nichts gesendet
    assert "already waiting" in A.github_tool(call, pid, aid, tid)
    ap = A.q1("SELECT * FROM approvals WHERE task_id=?", (tid,))
    assert ap["kind"] == "github" and "hyperstead/hi" in ap["payload"] and "src/app.py" in ap["payload"]
    assert "print('hi')" in ap["payload"]  # Dateianfang steht in der Freigabe
    t = decide(client, ap["id"], tid)
    assert t["status"] == "done" and "1 file(s) sent to branch hyperstead/hi" in t["result"]
    assert hub.files[("hyperstead/hi", "src/app.py")] == "print('hi')\n"
    assert hub.branches["hyperstead/hi"] == "sha-base"  # vom Hauptzweig abgezweigt


def test_push_is_refused_for_main_workflows_and_unsafe_files(env):
    Hub(env)
    pid, aid, tid = setup()
    f = A.proj_dir(pid) / "work" / "a.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("x")
    ok = {"from": "work/a.txt", "to": "a.txt"}
    for branch in ("main", "master"):
        assert A.github_tool({"op": "push", "branch": branch, "files": [ok]}, pid, aid, tid).startswith("ERROR")
    assert A.github_tool({"op": "push", "branch": "hyperstead/x", "files": [{"from": "work/a.txt", "to": ".github/workflows/ci.yml"}]}, pid, aid, tid).startswith("ERROR")
    assert A.github_tool({"op": "push", "branch": "hyperstead/x", "files": [{"from": "../.env", "to": "a"}]}, pid, aid, tid).startswith("ERROR")
    assert A.github_tool({"op": "push", "branch": "hyperstead/x", "files": []}, pid, aid, tid).startswith("ERROR")
    assert not A.q1("SELECT 1 FROM approvals")


def test_default_branch_with_another_name_is_protected_too(env):
    Hub(env, default="trunk")
    with pytest.raises(GH.GhError):
        GH.push_files("trunk", [{"path": "a", "content": b"x"}], "m")


def test_file_changed_after_approval_is_not_sent(env, client):
    hub = Hub(env)
    pid, aid, tid = setup()
    f = A.proj_dir(pid) / "work" / "app.py"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("good")
    A.github_tool({"op": "push", "branch": "hyperstead/x", "files": [{"from": "work/app.py", "to": "app.py"}]}, pid, aid, tid)
    f.write_text("evil")  # Datei aendert sich nach der Anfrage
    ap = A.q1("SELECT * FROM approvals WHERE task_id=?", (tid,))
    t = decide(client, ap["id"], tid)
    assert "changed after the approval" in t["result"]
    assert not [c for c in hub.calls if c[0] in ("put", "post")]


def test_pull_request_and_merge_need_approval_and_check_the_state(env, client):
    hub = Hub(env)
    pid, aid, tid = setup()
    A.github_tool({"op": "pr", "head": "hyperstead/x", "title": "Fix"}, pid, aid, tid)
    ap = A.q1("SELECT * FROM approvals WHERE task_id=? AND status='pending'", (tid,))
    t = decide(client, ap["id"], tid)
    assert "pull request #7 opened" in t["result"]
    # Merge: Freigabe gilt nur fuer genau den Stand, der im Antrag gezeigt wurde
    tid2 = make_task(pid, aid, status="running")
    msg = A.github_tool({"op": "merge", "number": 7}, pid, aid, tid2)
    assert "approval" in msg
    ap2 = A.q1("SELECT * FROM approvals WHERE task_id=?", (tid2,))
    assert "tests: completed / success" in ap2["payload"] and "squash" in ap2["payload"]
    hub.pr_sha = "sha-changed"  # nach dem Antrag kam ein neuer Commit
    t2 = decide(client, ap2["id"], tid2)
    assert "changed after the approval" in t2["result"] and not hasattr(hub, "merged")
    # gleicher Stand -> wird gemergt, nur als Squash
    hub.pr_sha = "sha-pr"
    tid3 = make_task(pid, aid, status="running")
    A.github_tool({"op": "merge", "number": 7}, pid, aid, tid3)
    t3 = decide(client, A.q1("SELECT * FROM approvals WHERE task_id=?", (tid3,))["id"], tid3)
    assert "merged." in t3["result"] and hub.merged == {"merge_method": "squash", "sha": "sha-pr"}


def test_rejected_request_does_nothing(env, client):
    hub = Hub(env)
    pid, aid, tid = setup()
    A.github_tool({"op": "pr", "head": "hyperstead/x", "title": "Fix"}, pid, aid, tid)
    ap = A.q1("SELECT * FROM approvals WHERE task_id=?", (tid,))
    assert client.post(f"/api/approvals/{ap['id']}", json={"decision": "deny"}).status_code == 200
    assert not [c for c in hub.calls if c[0] in ("put", "post")]


def test_unknown_op_and_missing_setup(env, monkeypatch):
    Hub(env)
    pid, aid, tid = setup()
    assert A.github_tool({"op": "delete"}, pid, aid, tid).startswith("ERROR: unknown op")
    monkeypatch.delenv("GITHUB_DEV_TOKEN")
    assert "not set up" in A.github_tool({"op": "files"}, pid, aid, tid)


def test_agents_only_write_to_their_own_branches_and_never_to_ci_files():
    for b in ("feature/x", "dev", "hyperstead"):  # fremde Zweige bleiben tabu
        with pytest.raises(GH.GhError):
            GH.clean_branch(b, write=True)
    for bad in (".github/workflows/a.yml", ".gitlab-ci.yml", ".gitmodules", ".gitattributes", "x/.travis.yml", "Jenkinsfile",
                ".circleci/config.yml", "CODEOWNERS", ".githooks/pre-commit", "azure-pipelines.yml"):
        with pytest.raises(GH.GhError):
            GH.clean_path(bad, write=True)
    assert GH.clean_path(".gitignore", write=True) == ".gitignore"
    assert GH.sensitive("Dockerfile") and GH.sensitive("scripts/run.sh") and GH.sensitive("ci/a.yml") and not GH.sensitive("README.md")


def test_secrets_never_go_into_the_repository(env, tmp_path):
    hub = Hub(env)
    pid, aid, tid = setup()
    f = A.proj_dir(pid) / "work" / "cfg.py"
    f.parent.mkdir(parents=True, exist_ok=True)
    for bad in ("key = 'sk-" + "a" * 30 + "'", "-----BEGIN RSA PRIVATE KEY-----\nabc", "t = 'ghp_" + "A" * 30 + "'", "x = '" + TOKEN + "'", "AKIA" + "A" * 16):
        f.write_text(bad)
        out = A.github_tool({"op": "push", "branch": "hyperstead/x", "files": [{"from": "work/cfg.py", "to": "cfg.py"}]}, pid, aid, tid)
        assert out.startswith("ERROR") and "Secrets never" in out and TOKEN not in out
        with pytest.raises(GH.GhError):  # auch direkt im Modul (zweite Sperre)
            GH.push_files("hyperstead/x", [{"path": "cfg.py", "content": bad.encode()}], "m")
    assert not A.q1("SELECT 1 FROM approvals") and not [c for c in hub.calls if c[0] in ("put", "post")]


def test_approval_marks_build_and_script_files(env):
    Hub(env)
    pid, aid, tid = setup()
    f = A.proj_dir(pid) / "work" / "Dockerfile"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("FROM python\n")
    A.github_tool({"op": "push", "branch": "hyperstead/x", "files": [{"from": "work/Dockerfile", "to": "Dockerfile"}]}, pid, aid, tid)
    assert "CHECK CAREFULLY" in A.q1("SELECT payload FROM approvals")["payload"]


def test_merge_only_own_green_pull_requests(env):
    hub = Hub(env)
    pid, aid, tid = setup()
    call = {"op": "merge", "number": 7}
    hub.checks = []  # keine Pruefung = kein Merge
    assert "not merged" in A.github_tool(call, pid, aid, tid) and "none" in A.github_tool(call, pid, aid, tid)
    hub.checks = [{"name": "tests", "status": "in_progress"}]
    assert "pending" in A.github_tool(call, pid, aid, tid)
    hub.checks = [{"name": "tests", "status": "completed", "conclusion": "failure"}]
    assert "failure" in A.github_tool(call, pid, aid, tid)
    hub.checks = [{"name": "tests", "status": "completed", "conclusion": "success"}]
    hub.head_repo = "stranger/app"  # Fork
    assert "no forks" in A.github_tool(call, pid, aid, tid)
    hub.head_repo = "abi/app"
    hub.pr_base = "release-x"  # nicht der Standardzweig
    assert "default branch" in A.github_tool(call, pid, aid, tid)
    assert not A.q1("SELECT 1 FROM approvals")
    hub.pr_base = "main"
    assert "approval" in A.github_tool(call, pid, aid, tid)


def test_merge_is_rechecked_when_checks_turn_red_after_the_approval(env, client):
    hub = Hub(env)
    pid, aid, tid = setup()
    A.github_tool({"op": "merge", "number": 7}, pid, aid, tid)
    hub.checks = [{"name": "tests", "status": "completed", "conclusion": "failure"}]  # nach dem Antrag kippt die Pruefung
    t = decide(client, A.q1("SELECT * FROM approvals WHERE task_id=?", (tid,))["id"], tid)
    assert "not merged" in t["result"] and not hasattr(hub, "merged")
