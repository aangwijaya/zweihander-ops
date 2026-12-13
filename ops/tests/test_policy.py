"""Policy tests: the rules in ops/tiers.yaml and ops/egress-allowlist, checked on every PR.

These test the real files, not fixtures. A change that loosens a rule past these bounds fails CI,
so loosening it means changing this file too, in the same reviewed PR.
"""
import ipaddress
import re
import sys
import unittest
from pathlib import Path

OPS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(OPS))
import container
import lib

# Paths whose change is hard to undo or changes what agents may do. Each must stay tier 3.
MUST_BE_TIER3 = [
    # contract, in both repos
    # the source of truth
    "docs/SPEC.md", "docs/adr/0011-x.md", "GLOSSARY.md",
    # dependencies: supply chain, and zwei-host may only use approved crates
    "Cargo.toml", "crates/zwei-host/Cargo.toml", "crates/zwei-core/Cargo.toml",
    # the Report and Fingerprint format, and Zweihander's own security code
    "crates/zwei-core/src/lib.rs", "crates/zwei-core/src/fingerprint.rs", "crates/zwei-core/src/safe_read.rs",
    "crates/zwei-tui/src/host.rs",
    # facts verified against official docs, and the gitleaks attribution
    "crates/zwei-coding-agent/rules/coding-agents.toml", "crates/zwei-code/rules/NOTICE-gitleaks",
    "LICENSE-MIT", "LICENSE-APACHE",
    # CI and the agents' own rules
    ".github/workflows/ci.yml", "CLAUDE.md", "AGENTS.md", ".claude/settings.json", ".agents/skills/x/SKILL.md",
    ".opencode/agent.md", "opencode.json", "skills-lock.json",
]
# Product code: never tier 1, whatever the tier 1 globs become.
CODE = ["crates/zwei-code/src/secrets.rs", "crates/zwei-code/rules/secrets.toml", "crates/zwei-host/src/rules/ssh.rs",
        "crates/zwei-tui/src/app.rs", "crates/zwei-code/build.rs", "testbed/docker-compose.yml"]

HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")

# Safe ranges for the sandbox and run limits.
LIMITS = {"sandbox_cpus": (1, 8), "sandbox_pids": (64, 4096), "budget_usd": (1, 10),
          "timeout_min": (10, 120), "review_timeout_min": (5, 60), "verify_timeout_min": (10, 60), "idle_min": (2, 30),
          "max_attempts": (1, 5), "ci_wait_min": (5, 60), "daily_budget_usd": (1, 50),
          "quota_pause_min": (15, 24 * 60), "poll_sec": (30, 600)}
MAX_MEMORY = 8 * 1024 ** 3


class TierPolicy(unittest.TestCase):
    cfg = lib.config()

    def test_sensitive_paths_stay_tier3(self):
        for path in MUST_BE_TIER3:
            self.assertEqual(lib.tier_of([path], self.cfg), 3, path)

    def test_product_code_is_never_tier1(self):
        for path in CODE:
            self.assertNotEqual(lib.tier_of([path], self.cfg), 1, path)

    def test_no_behavior_never_lists_code(self):
        """A source file here would let code changes skip the red check."""
        for path in self.cfg.get("no_behavior", []):
            self.assertFalse(lib.matches(path, ["*.rs", "*.toml", "*.go", "*.ts", "*.js", "*.py", "*.sql"]), path)
            self.assertFalse(any(ch in path for ch in "*?["), f"no_behavior must list exact files: {path}")
        for path in CODE:
            self.assertFalse(lib.matches(path, self.cfg.get("no_behavior", [])), path)

    def test_automerge_never_includes_tier3(self):
        allowed = {str(t) for t in self.cfg.get("automerge", [])}
        self.assertLessEqual(allowed, {"1", "2"}, f"automerge: {sorted(allowed)}")

    def test_always_allowed_never_opens_a_tier3_path(self):
        for path in self.cfg["always_allowed"]:
            self.assertNotEqual(lib.tier_of([path], self.cfg), 3, path)
            self.assertFalse(any(ch in path for ch in "*?["), f"always_allowed must list exact files: {path}")

    def test_limits_stay_in_safe_ranges(self):
        for key, (low, high) in LIMITS.items():
            value = self.cfg.get(key)
            self.assertIsInstance(value, int, key)
            self.assertTrue(low <= value <= high, f"{key}={value} outside {low}..{high}")
        memory = container.parse_bytes(self.cfg["sandbox_memory"])
        self.assertTrue(256 * 1024 ** 2 <= memory <= MAX_MEMORY, f"sandbox_memory={self.cfg['sandbox_memory']}")


class BudgetPolicy(unittest.TestCase):
    cfg = lib.config()

    def test_a_day_holds_at_least_one_whole_run(self):
        self.assertGreaterEqual(self.cfg["daily_budget_usd"], self.cfg["budget_usd"])

    def test_the_budget_day_is_a_real_time_zone(self):
        from zoneinfo import ZoneInfo
        ZoneInfo(self.cfg["budget_tz"])


class MergePolicy(unittest.TestCase):
    cfg = lib.config()

    def test_nothing_merges_by_itself_into_the_release_branch(self):
        import merge_policy
        self.assertEqual(merge_policy.tiers({**self.cfg, "integration_branch": "main"}), [])

    def test_tier3_never_merges_by_itself_even_if_listed(self):
        import merge_policy
        self.assertNotIn(3, merge_policy.tiers({**self.cfg, "integration_branch": "dev", "automerge": ["1", "2", "3"]}))

    def test_the_integration_branch_is_a_plain_branch_name(self):
        self.assertRegex(self.cfg["integration_branch"], r"^[a-z][a-z0-9-]*$")


class DispatchPolicy(unittest.TestCase):
    cfg = lib.config()

    def test_only_a_person_can_dispatch(self):
        login = self.cfg.get("human_login", "")
        self.assertRegex(login, r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$", "one GitHub login")
        self.assertNotIn("[bot]", login)
        self.assertFalse(login.startswith(("ts-agent", "ts-orchestrator")), "an App must never dispatch")


class IdentityPolicy(unittest.TestCase):
    cfg = lib.config()

    def test_identity_and_secret_store_are_known_values(self):
        self.assertIn(self.cfg.get("github_identity"), ("legacy", "apps"))
        self.assertIn(self.cfg.get("secret_store"), ("files", "creds"))

    def test_apps_mode_names_both_apps_and_keeps_their_keys_encrypted(self):
        if self.cfg.get("github_identity") != "apps":
            self.skipTest("still on the legacy identity")
        for role in ("agent", "orchestrator"):
            self.assertIsInstance(self.cfg.get(f"{role}_app_id"), int)
            self.assertGreater(self.cfg[f"{role}_app_id"], 0, role)
        self.assertEqual(self.cfg["secret_store"], "creds", "App private keys never sit in plain files")


class ProjectPolicy(unittest.TestCase):
    """Names that must agree, or the walls quietly stop working: a kill switch that misses the agent's boxes,
    a ledger or secret store split across two dirs, a reviewer grading its own model's work."""

    def test_the_ledger_and_secret_dirs_follow_the_project(self):
        # ledger.py and creds.py can't import lib, so they spell the name out.
        for module in ("ledger.py", "creds.py"):
            self.assertIn(f'"{lib.PROJECT}-ops"', (OPS / module).read_text(), module)

    def test_the_kill_switch_matches_every_box_ops_starts(self):
        prefix = "zw-"
        self.assertTrue(container.PROXY_NAME.startswith(prefix))
        self.assertIn(f'f"{prefix}{{agent}}-', (OPS / "run").read_text())
        self.assertIn(f'f"{prefix}check-', (OPS / "container.py").read_text())
        for script in ("stop", "service"):
            self.assertIn(f'"name=^{prefix}"', (OPS / script).read_text(), script)

    def test_every_worker_is_reviewed_and_verified_by_the_other_agent(self):
        normal = {**lib.config(), "claude_only": "false"}
        for repo in lib.REPOS:
            for label in ([], ["agent:claude"], ["agent:opencode"]):
                n = lib.to_node(repo, {"number": 1, "title": "t", "body": "", "state": "OPEN",
                                       "labels": [{"name": l} for l in label], "comments": []})
                self.assertNotEqual(lib.reviewer_of(n, normal), lib.worker_of(n), (repo, label))

    def test_claude_only_reviews_with_a_different_model(self):
        cfg = {"claude_model": "opus", "claude_only": "true", "claude_worker_model": "sonnet",
               "claude_review_model": "opus"}
        n = lib.to_node("zweihander", {"number": 1, "title": "t", "body": "", "state": "OPEN",
                                       "labels": [{"name": "agent:claude"}], "comments": []})
        self.assertEqual(lib.reviewer_of(n, cfg), "claude")
        self.assertEqual(lib.claude_model(cfg, review=False), "sonnet")
        self.assertEqual(lib.claude_model(cfg, review=True), "opus")
        with self.assertRaises(ValueError):
            lib.claude_model({**cfg, "claude_review_model": "sonnet"}, review=True)
        # The live config, whatever its mode, never has one model grade its own work.
        live = lib.config()
        if live.get("claude_only") == "true":
            self.assertNotEqual(lib.claude_model(live, False), lib.claude_model(live, True))
        # Outside claude_only both roles use claude_model, as before.
        self.assertEqual(lib.claude_model({"claude_model": "opus"}, review=False), "opus")
        off = {**cfg, "claude_only": "false"}
        self.assertEqual((lib.claude_model(off, False), lib.claude_model(off, True)), ("opus", "opus"))
        self.assertNotIn("verifier_agent", lib.config(), "a fixed verifier would grade its own model's nodes")
        source = (OPS / "run").read_text()
        self.assertEqual(source.count("reviewer_of(node, cfg)"), 2, "the review and the verifier both use reviewer_of")

    def test_fixture_secrets_must_say_they_are_fake(self):
        import checks
        self.assertTrue(checks.SECRET.search("ghp_" + "a" * 36))
        self.assertFalse(checks.FAKE_MARK.search("ghp_" + "a" * 36))
        self.assertTrue(checks.FAKE_MARK.search("ghp_EXAMPLE" + "a" * 30))


class EgressPolicy(unittest.TestCase):
    hosts = [line.split("#", 1)[0].strip() for line in container.ALLOWLIST.read_text().splitlines()]
    hosts = [h for h in hosts if h]

    def test_every_entry_is_one_exact_hostname(self):
        for host in self.hosts:
            self.assertRegex(host, HOST, f"not an exact lowercase hostname: {host!r}")

    def test_no_ip_addresses(self):
        for host in self.hosts:
            with self.assertRaises(ValueError, msg=host):
                ipaddress.ip_address(host)

    def test_no_duplicates(self):
        self.assertEqual(len(self.hosts), len(set(self.hosts)))

    def test_filter_matches_only_the_listed_host(self):
        # The proxy's filter is anchored, so an allowed host can't be used as a prefix or suffix.
        for pattern, host in zip(container.filter_lines(), self.hosts):
            self.assertRegex(host, pattern)
            self.assertNotRegex(f"evil.{host}", pattern)
            self.assertNotRegex(f"{host}.evil.com", pattern)


if __name__ == "__main__":
    unittest.main()
