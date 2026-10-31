"""`kbos maintenance`: apply factory/config/policies/retention.yaml. Safe to run from cron/Task Scheduler."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import yaml

from ..paths import POLICIES_DIR
from ..storage import tx


def run_maintenance(svc) -> dict:
    path = POLICIES_DIR / "retention.yaml"
    policy = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    conn = svc.db.conn
    out = {}

    def cutoff(days: int) -> str:
        return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")

    with tx(conn):
        if policy.get("events_days"):
            out["events_deleted"] = conn.execute(
                "DELETE FROM events WHERE created_at < ? AND (run_id = '_system' OR run_id IN "
                "(SELECT id FROM runs WHERE status IN ('done','failed','canceled')))",
                (cutoff(policy["events_days"]),)).rowcount
        if policy.get("conversations_days"):
            out["conversations_deleted"] = conn.execute("DELETE FROM conversations WHERE updated_at < ?",
                                                        (cutoff(policy["conversations_days"]),)).rowcount
        if policy.get("forgotten_memories_days"):
            old = [r[0] for r in conn.execute("SELECT id FROM memories WHERE status='forgotten' AND updated_at < ?",
                                              (cutoff(policy["forgotten_memories_days"]),))]
            for mid in old:
                conn.execute("UPDATE memories SET supersedes=NULL WHERE supersedes=?", (mid,))
                conn.execute("DELETE FROM memories WHERE id=?", (mid,))
            out["memories_purged"] = len(old)
    from ..observability import prune_prompts
    out["prompts_deleted"] = prune_prompts(svc.settings)     # opt-in prompt capture keeps keep_prompts_days
    from ..knowledge.cache import purge
    out["cache_expired"] = purge(conn)
    conn.execute("PRAGMA optimize")
    return out
