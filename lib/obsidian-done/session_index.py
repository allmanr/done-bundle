#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


REQUIRED_SECTIONS = (
    "What Changed",
    "Key Decisions",
    "Open Questions",
    "Next Steps",
    "Risks or Watchouts",
)

DATE_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NOTE_TS_RE = re.compile(r"^(?P<stamp>\d{8}-\d{6})")
NONE_RE = re.compile(r"^none(?: for this session)?\.?$", re.IGNORECASE)

STOP_WORDS = {
    "about",
    "after",
    "agent",
    "agents",
    "against",
    "also",
    "before",
    "branch",
    "branches",
    "built",
    "change",
    "changes",
    "check",
    "checks",
    "closed",
    "commit",
    "commits",
    "completed",
    "conversation",
    "created",
    "current",
    "decision",
    "decisions",
    "deferred",
    "done",
    "feature",
    "file",
    "files",
    "fixed",
    "follow",
    "followup",
    "followups",
    "future",
    "git",
    "github",
    "implemented",
    "implementation",
    "issue",
    "issues",
    "main",
    "master",
    "merge",
    "next",
    "note",
    "notes",
    "open",
    "path",
    "paths",
    "plan",
    "project",
    "projects",
    "pull",
    "question",
    "questions",
    "repo",
    "repos",
    "review",
    "reviewed",
    "risk",
    "risks",
    "session",
    "sessions",
    "step",
    "steps",
    "summary",
    "task",
    "tasks",
    "updated",
    "using",
    "watchout",
    "watchouts",
    "what",
    "worktree",
}


def slugify(value: str) -> str:
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    text = re.sub(r"-{2,}", "-", text)
    return text.strip("-") or "unknown"


def strip_markdown(text: str) -> str:
    cleaned = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", r"\2", text)
    cleaned = re.sub(r"\[\[([^\]]+)\]\]", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = cleaned.replace("`", "")
    cleaned = cleaned.replace("**", "")
    cleaned = cleaned.replace("__", "")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def truncate(text: str, limit: int = 120) -> str:
    cleaned = strip_markdown(text)
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def parse_frontmatter_value(raw: str) -> Any:
    value = raw.strip()
    if not value:
        return ""
    if value.startswith('"') and value.endswith('"'):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        parts: list[str] = []
        current: list[str] = []
        quote: str | None = None
        for char in inner:
            if quote:
                current.append(char)
                if char == quote:
                    quote = None
                continue
            if char in {'"', "'"}:
                current.append(char)
                quote = char
                continue
            if char == ",":
                parts.append("".join(current).strip())
                current = []
                continue
            current.append(char)
        if current:
            parts.append("".join(current).strip())
        return [parse_frontmatter_value(part) for part in parts if part]
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    return value


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    raw_frontmatter = text[4:end]
    body = text[end + 5 :]
    data: dict[str, Any] = {}
    for line in raw_frontmatter.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, raw_value = line.split(":", 1)
        data[key.strip()] = parse_frontmatter_value(raw_value)
    return data, body


def extract_sections(body: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = defaultdict(list)
    current: str | None = None
    for raw_line in body.splitlines():
        heading = re.match(r"^##\s+(.*?)\s*$", raw_line)
        if heading:
            current = heading.group(1).strip()
            continue
        if current is not None:
            sections[current].append(raw_line.rstrip())
    return dict(sections)


def extract_list_items(lines: list[str]) -> list[str]:
    items: list[str] = []
    current: list[str] = []
    for raw_line in lines:
        line = raw_line.strip()
        if re.match(r"^(-|\*|\d+\.)\s+", line):
            if current:
                items.append(strip_markdown(" ".join(current)))
            current = [re.sub(r"^(-|\*|\d+\.)\s+", "", line)]
            continue
        if current and line:
            current.append(line)
    if current:
        items.append(strip_markdown(" ".join(current)))
    return [item for item in (item.strip() for item in items) if item]


def normalize_items(items: list[str]) -> list[str]:
    normalized: list[str] = []
    for item in items:
        cleaned = item.strip()
        if not cleaned or NONE_RE.fullmatch(cleaned):
            continue
        normalized.append(cleaned)
    return normalized


def parse_iso_or_none(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def timestamp_from_name(name: str) -> datetime | None:
    match = NOTE_TS_RE.match(name)
    if not match:
        return None
    try:
        return datetime.strptime(match.group("stamp"), "%Y%m%d-%H%M%S")
    except ValueError:
        return None


def derive_canonical_repo(frontmatter: dict[str, Any], note_path: Path) -> tuple[str, str]:
    repo = str(frontmatter.get("canonical_repo") or frontmatter.get("repo") or note_path.parent.name)
    worktree_name = str(frontmatter.get("worktree_name") or "")
    cwd = str(frontmatter.get("cwd") or "")
    worktree_match = re.search(r"/\.worktrees/([^/]+)", cwd)
    if worktree_match:
        canonical_repo = Path(cwd[: worktree_match.start()]).name or repo
        return canonical_repo, worktree_match.group(1)
    if worktree_name:
        return repo, worktree_name
    return repo, repo


def extract_refs(text: str) -> tuple[list[int], list[int]]:
    issues = {int(match) for match in re.findall(r"(?<![A-Za-z0-9])#(\d+)\b", text)}
    issues.update(int(match) for match in re.findall(r"\bissue\s*#(\d+)\b", text, flags=re.IGNORECASE))
    prs = {int(match) for match in re.findall(r"\bPR\s*#(\d+)\b", text, flags=re.IGNORECASE)}
    return sorted(issues), sorted(prs)


def infer_kind(text: str) -> str:
    lower = text.lower()
    if any(token in lower for token in ("review", "merge blocker", "do not merge", "code review")):
        return "review"
    if any(token in lower for token in ("design doc", "design", "plan", "planning")):
        return "design"
    if any(token in lower for token in ("configured", "install", "deploy", "ghostty", "workflow")):
        return "ops"
    if any(token in lower for token in ("explored", "researched", "investigated", "discovery")):
        return "research"
    if any(token in lower for token in ("implemented", "fixed", "added", "created", "rewrote", "refactored", "migrated")):
        return "implementation"
    return "session"


def infer_topics(repo: str, branch: str, summary: str) -> list[str]:
    candidates = re.split(r"[^a-z0-9]+", f"{repo} {branch} {summary}".lower())
    tokens: list[str] = []
    for token in candidates:
        if len(token) < 3 or token.isdigit() or token in STOP_WORDS:
            continue
        tokens.append(token)
    counts = Counter(tokens)
    ordered = sorted(counts.items(), key=lambda item: (-item[1], tokens.index(item[0]), item[0]))
    return [token for token, _ in ordered[:5]]


def infer_status(summary: str, sections: dict[str, list[str]], open_loops: list[dict[str, str]]) -> str:
    lower = f"{summary} {' '.join(sum(sections.values(), []))}".lower()
    blocked_tokens = (
        "do not merge",
        "blocked",
        "merge blocker",
        "hard-to-detect memory loss",
        "silent drop",
    )
    if any(token in lower for token in blocked_tokens):
        return "blocked"
    if open_loops:
        return "open"
    return "completed"


def make_link(relative_path: Path) -> str:
    return f"AI Sessions/{relative_path.with_suffix('').as_posix()}"


def format_frontmatter_value(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True)


def validate_body(body: str) -> list[str]:
    sections = extract_sections(body)
    return [heading for heading in REQUIRED_SECTIONS if heading not in sections]


def render_note(
    body: str,
    note_path: Path,
    captured_at: str,
    agent: str,
    conversation_id: str,
    repo: str,
    worktree_name: str,
    branch: str,
    commit: str,
    cwd: str,
) -> tuple[str, dict[str, Any]]:
    sections = extract_sections(body)
    items_by_section = {
        heading: normalize_items(extract_list_items(sections.get(heading, [])))
        for heading in REQUIRED_SECTIONS
    }
    summary_source = (
        items_by_section["What Changed"]
        or items_by_section["Key Decisions"]
        or items_by_section["Open Questions"]
        or [f"Session Done - {repo}"]
    )
    summary = truncate(summary_source[0], 140)
    title = summary or f"Session Done - {repo}"
    combined_text = " ".join(
        value
        for values in items_by_section.values()
        for value in values
    )
    issues, prs = extract_refs(combined_text)
    topics = infer_topics(repo, branch, summary)
    open_loops: list[dict[str, str]] = []
    for kind, heading in (
        ("question", "Open Questions"),
        ("next-step", "Next Steps"),
        ("risk", "Risks or Watchouts"),
    ):
        for item in items_by_section[heading]:
            open_loops.append({"kind": kind, "text": item, "status": "open"})
    kind = infer_kind(f"{summary} {combined_text}")
    status = infer_status(summary, sections, open_loops)
    warnings: list[str] = []
    if agent == "unknown":
        warnings.append("unknown-agent")
    if conversation_id == "unknown":
        warnings.append("unknown-conversation-id")
    note_id = note_path.stem
    frontmatter: dict[str, Any] = {
        "note_id": note_id,
        "created": captured_at,
        "captured_at": captured_at,
        "agent": agent,
        "conversation_id": conversation_id,
        "session_id": conversation_id,
        "repo": repo,
        "canonical_repo": repo,
        "worktree_name": worktree_name,
        "branch": branch,
        "commit": commit,
        "cwd": cwd,
        "title": title,
        "summary": summary,
        "kind": kind,
        "status": status,
        "issues": issues,
        "prs": prs,
        "topics": topics,
        "open_loops_count": len(open_loops),
        "tags": ["ai-session", "done", agent, f"repo-{slugify(repo)}"],
    }
    if warnings:
        frontmatter["capture_warnings"] = warnings
    lines = ["---"]
    ordered_keys = (
        "note_id",
        "created",
        "captured_at",
        "agent",
        "conversation_id",
        "session_id",
        "repo",
        "canonical_repo",
        "worktree_name",
        "branch",
        "commit",
        "cwd",
        "title",
        "summary",
        "kind",
        "status",
        "issues",
        "prs",
        "topics",
        "open_loops_count",
        "capture_warnings",
        "tags",
    )
    for key in ordered_keys:
        if key in frontmatter:
            lines.append(f"{key}: {format_frontmatter_value(frontmatter[key])}")
    lines.extend(["---", "", f"# {title}", "", body.rstrip(), ""])
    return "\n".join(lines), frontmatter


def write_note_command(args: argparse.Namespace) -> int:
    body = Path(args.body_file).read_text(encoding="utf-8")
    missing = validate_body(body)
    if missing:
        print(
            "obsidian-done-note: missing required sections: " + ", ".join(missing),
            file=sys.stderr,
        )
        return 1
    note_path = Path(args.out_file)
    note_text, frontmatter = render_note(
        body=body,
        note_path=note_path,
        captured_at=args.captured_at,
        agent=args.agent,
        conversation_id=args.conversation_id,
        repo=args.repo,
        worktree_name=args.worktree_name,
        branch=args.branch,
        commit=args.commit,
        cwd=args.cwd,
    )
    note_path.write_text(note_text, encoding="utf-8")
    for warning in frontmatter.get("capture_warnings", []):
        print(f"obsidian-done-note: warning: {warning}", file=sys.stderr)
    return 0


def parse_note(note_path: Path, ai_root: Path) -> dict[str, Any]:
    raw_text = note_path.read_text(encoding="utf-8", errors="replace")
    frontmatter, body = split_frontmatter(raw_text)
    sections = extract_sections(body)
    section_items = {
        heading: normalize_items(extract_list_items(sections.get(heading, [])))
        for heading in REQUIRED_SECTIONS
    }
    relative_path = note_path.relative_to(ai_root)
    captured_at = frontmatter.get("captured_at") or frontmatter.get("created") or ""
    captured_dt = parse_iso_or_none(captured_at) or timestamp_from_name(note_path.name)
    repo, worktree_name = derive_canonical_repo(frontmatter, note_path)
    summary = str(frontmatter.get("summary") or "").strip()
    if not summary:
        summary_source = (
            section_items["What Changed"]
            or section_items["Key Decisions"]
            or section_items["Open Questions"]
            or [note_path.stem]
        )
        summary = truncate(summary_source[0], 140)
    title = str(frontmatter.get("title") or "").strip()
    if not title:
        heading_match = re.search(r"^#\s+(.*?)\s*$", body, flags=re.MULTILINE)
        title = heading_match.group(1).strip() if heading_match else summary
    combined_text = " ".join(
        value
        for values in section_items.values()
        for value in values
    )
    issues, prs = extract_refs(combined_text)
    issues = sorted(set(int(value) for value in (frontmatter.get("issues") or issues)))
    prs = sorted(set(int(value) for value in (frontmatter.get("prs") or prs)))
    topics = list(frontmatter.get("topics") or infer_topics(repo, str(frontmatter.get("branch") or ""), summary))
    open_loops: list[dict[str, str]] = []
    for kind, heading in (
        ("question", "Open Questions"),
        ("next-step", "Next Steps"),
        ("risk", "Risks or Watchouts"),
    ):
        for item in section_items[heading]:
            open_loops.append({"kind": kind, "status": "open", "text": item})
    status = str(frontmatter.get("status") or infer_status(summary, sections, open_loops))
    kind = str(frontmatter.get("kind") or infer_kind(f"{summary} {combined_text}"))
    note_id = str(frontmatter.get("note_id") or note_path.stem)
    conversation_id = str(frontmatter.get("conversation_id") or frontmatter.get("session_id") or "unknown")
    warnings = list(frontmatter.get("capture_warnings") or [])
    if str(frontmatter.get("agent") or "") == "unknown" and "unknown-agent" not in warnings:
        warnings.append("unknown-agent")
    if conversation_id == "unknown" and "unknown-conversation-id" not in warnings:
        warnings.append("unknown-conversation-id")
    return {
        "note_id": note_id,
        "path": relative_path.as_posix(),
        "link": make_link(relative_path),
        "captured_at": captured_dt.isoformat() if captured_dt else str(captured_at),
        "sort_key": captured_dt.isoformat() if captured_dt else note_path.name,
        "agent": str(frontmatter.get("agent") or "unknown"),
        "conversation_id": conversation_id,
        "repo": repo,
        "canonical_repo": repo,
        "worktree_name": worktree_name,
        "branch": str(frontmatter.get("branch") or "no-git"),
        "commit": str(frontmatter.get("commit") or ""),
        "cwd": str(frontmatter.get("cwd") or ""),
        "title": title,
        "summary": summary,
        "kind": kind,
        "status": status,
        "issues": issues,
        "prs": prs,
        "topics": topics,
        "open_loops_count": len(open_loops),
        "warnings": warnings,
        "sections": section_items,
        "open_loops": open_loops,
        "body": body.strip(),
    }


def is_session_note(ai_root: Path, note_path: Path) -> bool:
    try:
        relative = note_path.relative_to(ai_root)
    except ValueError:
        return False
    if len(relative.parts) != 3 or note_path.suffix != ".md":
        return False
    year, day_dir, _ = relative.parts
    return year.isdigit() and len(year) == 4 and bool(DATE_DIR_RE.fullmatch(day_dir))


def session_link(record: dict[str, Any], alias: str | None = None) -> str:
    label = alias or f"{record['captured_at'][:16]} {record['agent']} {record['repo']}"
    return f"[[{record['link']}|{label}]]"


def format_ref_list(record: dict[str, Any]) -> str:
    refs = [f"PR#{value}" for value in record["prs"]]
    issue_values = [value for value in record["issues"] if value not in record["prs"]]
    refs.extend(f"#{value}" for value in issue_values)
    return ", ".join(refs[:6])


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def build_index(records: list[dict[str, Any]]) -> str:
    agents = sorted({record["agent"] for record in records})
    repos = sorted({record["repo"] for record in records})
    total_loops = sum(record["open_loops_count"] for record in records)
    lines = [
        "# AI Session Index",
        "",
        f"Generated from session notes on {datetime.now().isoformat(timespec='seconds')}.",
        f"Sessions: {len(records)} | Open loops: {total_loops} | Repos: {len(repos)} | Agents: {len(agents)}",
        "",
        "- [[AI Sessions/OPEN-LOOPS|Open Loops]]",
        "- [[AI Sessions/THREADS|Threads]]",
        "- [[AI Sessions/By Repo/index|By Repo]]",
        "- [[AI Sessions/By Agent/index|By Agent]]",
        "",
        "## Sessions",
    ]
    for record in sorted(records, key=lambda item: item["sort_key"], reverse=True):
        refs = format_ref_list(record)
        ref_part = f" | refs:`{refs}`" if refs else ""
        lines.append(
            f"- {record['captured_at'][:16]} | `{record['agent']}` | "
            f"{session_link(record, alias=record['repo'])} | status:`{record['status']}` | "
            f"branch:`{record['branch']}` | open:`{record['open_loops_count']}`{ref_part} | {record['summary']}"
        )
    return "\n".join(lines)


def build_open_loops(records: list[dict[str, Any]]) -> str:
    lines = [
        "# Open Loops",
        "",
        f"Generated from session notes on {datetime.now().isoformat(timespec='seconds')}.",
        "",
    ]
    grouped: dict[str, list[tuple[dict[str, Any], dict[str, str]]]] = defaultdict(list)
    for record in records:
        for loop in record["open_loops"]:
            grouped[record["repo"]].append((record, loop))
    if not grouped:
        lines.append("No open loops found.")
        return "\n".join(lines)
    for repo in sorted(grouped):
        lines.append(f"## {repo}")
        for record, loop in sorted(grouped[repo], key=lambda item: item[0]["sort_key"], reverse=True):
            lines.append(
                f"- [{loop['kind']}] {session_link(record)} | branch:`{record['branch']}` | {loop['text']}"
            )
        lines.append("")
    return "\n".join(lines)


def build_threads(records: list[dict[str, Any]]) -> str:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[record["conversation_id"]].append(record)
    lines = [
        "# Threads",
        "",
        f"Generated from session notes on {datetime.now().isoformat(timespec='seconds')}.",
        "",
    ]
    multi_note_threads = {
        key: value
        for key, value in grouped.items()
        if key and key != "unknown" and len(value) > 1
    }
    if not multi_note_threads:
        lines.append("No multi-note threads found.")
        return "\n".join(lines)
    for conversation_id, items in sorted(
        multi_note_threads.items(),
        key=lambda item: max(record["sort_key"] for record in item[1]),
        reverse=True,
    ):
        lines.append(f"## `{conversation_id}`")
        for record in sorted(items, key=lambda item: item["sort_key"]):
            lines.append(
                f"- {record['captured_at'][:16]} | `{record['agent']}` | `{record['branch']}` | "
                f"{session_link(record, alias=record['repo'])} | {record['summary']}"
            )
        lines.append("")
    return "\n".join(lines)


def build_repo_pages(records: list[dict[str, Any]], ai_root: Path) -> None:
    by_repo_dir = ai_root / "By Repo"
    by_repo_dir.mkdir(parents=True, exist_ok=True)
    for managed in by_repo_dir.glob("*.md"):
        managed.unlink()
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[record["repo"]].append(record)
    index_lines = [
        "# By Repo",
        "",
        f"Generated from session notes on {datetime.now().isoformat(timespec='seconds')}.",
        "",
    ]
    for repo in sorted(groups):
        slug = slugify(repo)
        index_lines.append(f"- [[AI Sessions/By Repo/{slug}|{repo}]]")
        repo_records = sorted(groups[repo], key=lambda item: item["sort_key"], reverse=True)
        open_loop_total = sum(item["open_loops_count"] for item in repo_records)
        page_lines = [
            f"# AI Sessions - {repo}",
            "",
            f"Sessions: {len(repo_records)} | Open loops: {open_loop_total}",
            "",
            "## Open Loops",
        ]
        if open_loop_total:
            for record in repo_records:
                for loop in record["open_loops"]:
                    page_lines.append(
                        f"- [{loop['kind']}] {session_link(record)} | branch:`{record['branch']}` | {loop['text']}"
                    )
        else:
            page_lines.append("No open loops.")
        page_lines.extend(["", "## Sessions"])
        for record in repo_records:
            refs = format_ref_list(record)
            ref_part = f" | refs:`{refs}`" if refs else ""
            page_lines.append(
                f"- {record['captured_at'][:16]} | `{record['agent']}` | status:`{record['status']}` | "
                f"branch:`{record['branch']}` | open:`{record['open_loops_count']}`{ref_part} | "
                f"{session_link(record)} | {record['summary']}"
            )
        write_text(by_repo_dir / f"{slug}.md", "\n".join(page_lines))
    write_text(by_repo_dir / "index.md", "\n".join(index_lines))


def build_agent_pages(records: list[dict[str, Any]], ai_root: Path) -> None:
    by_agent_dir = ai_root / "By Agent"
    by_agent_dir.mkdir(parents=True, exist_ok=True)
    for managed in by_agent_dir.glob("*.md"):
        managed.unlink()
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[record["agent"]].append(record)
    index_lines = [
        "# By Agent",
        "",
        f"Generated from session notes on {datetime.now().isoformat(timespec='seconds')}.",
        "",
    ]
    for agent in sorted(groups):
        slug = slugify(agent)
        index_lines.append(f"- [[AI Sessions/By Agent/{slug}|{agent}]]")
        agent_records = sorted(groups[agent], key=lambda item: item["sort_key"], reverse=True)
        page_lines = [
            f"# AI Sessions - {agent}",
            "",
            f"Sessions: {len(agent_records)}",
            "",
            "## Sessions",
        ]
        for record in agent_records:
            refs = format_ref_list(record)
            ref_part = f" | refs:`{refs}`" if refs else ""
            page_lines.append(
                f"- {record['captured_at'][:16]} | `{record['repo']}` | status:`{record['status']}` | "
                f"branch:`{record['branch']}` | open:`{record['open_loops_count']}`{ref_part} | "
                f"{session_link(record)} | {record['summary']}"
            )
        write_text(by_agent_dir / f"{slug}.md", "\n".join(page_lines))
    write_text(by_agent_dir / "index.md", "\n".join(index_lines))


def write_jsonl(records: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in sorted(records, key=lambda item: item["sort_key"]):
            handle.write(json.dumps(record, ensure_ascii=True, sort_keys=True) + "\n")


def write_sqlite(records: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            """
            CREATE TABLE sessions (
                path TEXT PRIMARY KEY,
                note_id TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                agent TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                repo TEXT NOT NULL,
                canonical_repo TEXT NOT NULL,
                worktree_name TEXT NOT NULL,
                branch TEXT NOT NULL,
                commit_sha TEXT NOT NULL,
                cwd TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                issues_json TEXT NOT NULL,
                prs_json TEXT NOT NULL,
                topics_json TEXT NOT NULL,
                warnings_json TEXT NOT NULL,
                open_loops_count INTEGER NOT NULL,
                link TEXT NOT NULL,
                body TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE open_loops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                note_id TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                agent TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                repo TEXT NOT NULL,
                branch TEXT NOT NULL,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                text TEXT NOT NULL,
                path TEXT NOT NULL,
                link TEXT NOT NULL
            )
            """
        )
        fts_enabled = True
        try:
            connection.execute(
                """
                CREATE VIRTUAL TABLE sessions_fts USING fts5(
                    note_id, title, summary, body, repo, agent, branch, status, topics, path
                )
                """
            )
            connection.execute(
                """
                CREATE VIRTUAL TABLE open_loops_fts USING fts5(
                    note_id, repo, agent, branch, kind, status, text, path
                )
                """
            )
        except sqlite3.OperationalError:
            fts_enabled = False
        for record in records:
            connection.execute(
                """
                INSERT INTO sessions (
                    path,
                    note_id,
                    captured_at,
                    agent,
                    conversation_id,
                    repo,
                    canonical_repo,
                    worktree_name,
                    branch,
                    commit_sha,
                    cwd,
                    title,
                    summary,
                    kind,
                    status,
                    issues_json,
                    prs_json,
                    topics_json,
                    warnings_json,
                    open_loops_count,
                    link,
                    body
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["path"],
                    record["note_id"],
                    record["captured_at"],
                    record["agent"],
                    record["conversation_id"],
                    record["repo"],
                    record["canonical_repo"],
                    record["worktree_name"],
                    record["branch"],
                    record["commit"],
                    record["cwd"],
                    record["title"],
                    record["summary"],
                    record["kind"],
                    record["status"],
                    json.dumps(record["issues"], ensure_ascii=True),
                    json.dumps(record["prs"], ensure_ascii=True),
                    json.dumps(record["topics"], ensure_ascii=True),
                    json.dumps(record["warnings"], ensure_ascii=True),
                    record["open_loops_count"],
                    record["link"],
                    record["body"],
                ),
            )
            if fts_enabled:
                connection.execute(
                    """
                    INSERT INTO sessions_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record["note_id"],
                        record["title"],
                        record["summary"],
                        record["body"],
                        record["repo"],
                        record["agent"],
                        record["branch"],
                        record["status"],
                        " ".join(record["topics"]),
                        record["path"],
                    ),
                )
            for loop in record["open_loops"]:
                connection.execute(
                    """
                    INSERT INTO open_loops (
                        note_id, captured_at, agent, conversation_id, repo, branch, kind, status, text, path, link
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record["note_id"],
                        record["captured_at"],
                        record["agent"],
                        record["conversation_id"],
                        record["repo"],
                        record["branch"],
                        loop["kind"],
                        loop["status"],
                        loop["text"],
                        record["path"],
                        record["link"],
                    ),
                )
                if fts_enabled:
                    connection.execute(
                        """
                        INSERT INTO open_loops_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            record["note_id"],
                            record["repo"],
                            record["agent"],
                            record["branch"],
                            loop["kind"],
                            loop["status"],
                            loop["text"],
                            record["path"],
                        ),
                    )
        connection.commit()
    finally:
        connection.close()


def reindex_vault(vault: str) -> None:
    ai_root = Path(vault).expanduser() / "AI Sessions"
    ai_root.mkdir(parents=True, exist_ok=True)
    records = [
        parse_note(path, ai_root)
        for path in sorted(ai_root.rglob("*.md"))
        if is_session_note(ai_root, path)
    ]
    records.sort(key=lambda item: item["sort_key"])
    write_text(ai_root / "INDEX.md", build_index(records))
    write_text(ai_root / "OPEN-LOOPS.md", build_open_loops(records))
    write_text(ai_root / "THREADS.md", build_threads(records))
    build_repo_pages(records, ai_root)
    build_agent_pages(records, ai_root)
    write_jsonl(records, ai_root / "sessions.jsonl")
    write_sqlite(records, ai_root / "sessions.sqlite")


def reindex_command(args: argparse.Namespace) -> int:
    reindex_vault(args.vault)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate and reindex Obsidian AI session notes.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    write_note = subparsers.add_parser("write-note", help="Render a note file with structured frontmatter.")
    write_note.add_argument("--body-file", required=True)
    write_note.add_argument("--out-file", required=True)
    write_note.add_argument("--captured-at", required=True)
    write_note.add_argument("--agent", required=True)
    write_note.add_argument("--conversation-id", required=True)
    write_note.add_argument("--repo", required=True)
    write_note.add_argument("--worktree-name", required=True)
    write_note.add_argument("--branch", required=True)
    write_note.add_argument("--commit", required=True)
    write_note.add_argument("--cwd", required=True)
    write_note.set_defaults(func=write_note_command)

    reindex = subparsers.add_parser("reindex", help="Rebuild generated indexes from session notes.")
    reindex.add_argument("--vault", required=True)
    reindex.set_defaults(func=reindex_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
