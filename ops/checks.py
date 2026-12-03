"""Deterministic exit gate for a node. Every check returns evidence, never an opinion."""
import hashlib
import re
import shutil
import tempfile
from pathlib import Path

from lib import CONTRACT_FILES, GREEN, HANDOFF_FIELDS, matches, parse_handoff, run_code, sh, tier_of

SECRET = re.compile(r"sk-or-[A-Za-z0-9-]{10,}|sb_secret_[A-Za-z0-9_-]{10,}|GOCSPX-[A-Za-z0-9_-]{10,}"
                    r"|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}|postgres(ql)?://[^<\s:]+:[^<\s@]+@"
                    r"|(?<![A-Za-z0-9])sk-ant-[A-Za-z0-9_-]{10,}|(?<![A-Za-z0-9])sk-(proj-)?[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}"
                    r"|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}"
                    r"|xox[abposr]-[A-Za-z0-9-]{10,}|sk_live_[A-Za-z0-9]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
# Zweihander is a secret scanner, so its fixtures must hold secret-shaped values. A fixture line may match
# SECRET only when it also says it is fake (ghp_EXAMPLE..., the app repo's CLAUDE.md); a real key never does.
FIXTURES = ["crates/*/tests/fixtures/*"]
FAKE_MARK = re.compile(r"EXAMPLE|FAKE|DUMMY|NOT[_-]?A[_-]?REAL", re.I)
# Rust unit tests live inside the source file, so they can't be laid over the base commit on their own.
# The tests that prove a node are integration tests: one file per target in crates/<crate>/tests/.
TEST_FILE = ["crates/*/tests/*.rs"]


def fail(check, expected, saw):
    return {"check": check, "expected": expected, "saw": saw}


def changed_files(wt, base):
    out = sh(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=wt).stdout
    return [line for line in out.splitlines() if line]


def is_test(path):
    return matches(path, TEST_FILE) and not matches(path, FIXTURES)


def tested_sources(path):
    """The source files a test file belongs to: crates/c/tests/a.rs -> crates/c/src/a.rs, crates/c/src/a/mod.rs."""
    rust = re.fullmatch(r"(crates/[^/]+)/tests/([^/]+)\.rs", path)
    return [f"{rust.group(1)}/src/{rust.group(2)}.rs", f"{rust.group(1)}/src/{rust.group(2)}/mod.rs"] if rust else []


def check_fence(files, block, cfg):
    fence = block.get("fence", [])
    outside = [f for f in files if not matches(f, fence) and not matches(f, cfg["always_allowed"])
               and not any(matches(src, fence) for src in tested_sources(f))]
    return [fail("fence", f"changes only inside {fence}", f"outside: {outside}")] if outside else []


def check_contract(files, labels):
    touched = [f for f in files if f in CONTRACT_FILES]
    if touched and "contract-change" not in labels:
        return [fail("contract", "no contract edits without the contract-change label", str(touched))]
    return []


def check_secrets(wt, base, files):
    failures = []
    if any(Path(f).name == ".env" for f in files):
        failures.append(fail("secrets", "no .env committed", "a .env file is in the diff"))
    diff = sh(["git", "diff", "-U0", f"{base}...HEAD"], cwd=wt).stdout
    current, hits = None, []
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("+") and SECRET.search(line):
            if not (current and matches(current, FIXTURES) and FAKE_MARK.search(line)):
                hits.append(current or "?")
    if hits:
        failures.append(fail("secrets", "no credentials in added lines (fixtures: only values marked EXAMPLE or FAKE)",
                             f"a credential pattern matched in {sorted(set(hits))}"))
    return failures


def check_handoff(text):
    if not text:
        return [fail("handoff", "a handoff file", "none written")]
    fields = parse_handoff(text)
    missing = [name for name in HANDOFF_FIELDS if name not in fields]
    if missing:
        return [fail("handoff", f"fields {HANDOFF_FIELDS}", f"missing: {missing}")]
    status = fields["STATUS"].split()[0]
    if status not in ("done", "gap", "needs_human"):
        return [fail("handoff", "STATUS done, gap or needs_human", status)]
    return []


def run_commands(commands, wt, name, repo="zweihander", cfg=None):
    for command in commands:
        done = run_code(command, wt, repo, cfg or {}, timeout=1200)
        if done.returncode:
            tail = (done.stdout + done.stderr).strip()[-1500:]
            return [fail(name, f"`{command}` exits 0", tail)]
    return []


def check_red(wt, base, files, block, cfg, repo="zweihander"):
    """The node's new tests must fail on the base commit, or they prove nothing. The tests go over the base
    with the fixtures they read, so a missing fixture can't be what makes them fail."""
    code = [f for f in files if not matches(f, cfg["tier1"]) and not matches(f, cfg.get("no_behavior", []))]
    if not code or block.get("red") == "false":
        return []
    tests = [f for f in files if is_test(f) and (Path(wt) / f).exists()]
    fixtures = [f for f in files if matches(f, FIXTURES) and (Path(wt) / f).exists()]
    if not tests:
        return [fail("red", "code changes come with test changes", f"no tests changed for {code[:5]}")]
    commands = block.get("checks", [])
    if not commands:
        return [fail("red", "the node block lists checks", "no checks")]
    merge_base = sh(["git", "merge-base", base, "HEAD"], cwd=wt).stdout.strip()
    tmp = Path(tempfile.mkdtemp(prefix="red-")) / "tree"
    sh(["git", "worktree", "add", "--detach", "-q", str(tmp), merge_base], cwd=wt)
    try:
        for test in tests + fixtures:
            target = tmp / test
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(wt) / test, target)
        if all(run_code(c, str(tmp), repo, cfg, timeout=1200).returncode == 0 for c in commands):
            return [fail("red", "new tests fail on the base commit", "they pass without the change")]
        return []
    finally:
        sh(["git", "worktree", "remove", "--force", str(tmp)], cwd=wt, check=False)
        shutil.rmtree(tmp.parent, ignore_errors=True)


def gate(node, wt, cfg, handoff_text, base="origin/main", run_green=True):
    block = node.block or {}
    files = changed_files(wt, base)
    failures = check_handoff(handoff_text)
    if not files:
        failures.append(fail("diff", "at least one committed change", "empty diff against base"))
    failures += check_fence(files, block, cfg)
    failures += check_contract(files, node.labels)
    failures += check_secrets(wt, base, files)
    if run_green and not failures:
        failures += run_commands(GREEN[node.repo] + block.get("checks", []), wt, "green", node.repo, cfg)
    if not failures:
        failures += check_red(wt, base, files, block, cfg, node.repo)
    return {"tier": tier_of(files, cfg), "files": files, "failures": failures}


def saw_key(failures):
    text = "|".join(f"{f['check']}:{f['saw']}" for f in failures)
    return hashlib.sha256(re.sub(r"\d+(\.\d+)?m?s\b", "", text).encode()).hexdigest()[:16]


def feedback(failures, block, dead_ends):
    lines = []
    for item in failures:
        lines += [f"EXPECTED: {item['expected']}", f"SAW: {item['saw']}"]
    lines.append(f"FENCE: {block.get('fence', [])}")
    lines.append("DEAD ENDS: " + ("; ".join(dead_ends) if dead_ends else "none yet"))
    return "\n".join(lines)
