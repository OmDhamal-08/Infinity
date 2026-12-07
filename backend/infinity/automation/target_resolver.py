"""Unified offline resolver across apps, folders, websites, Gmail, profiles, and workflows."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from infinity.automation.app_store import AppStore
from infinity.automation.automation_store import AutomationStore, singular_plural_variants
from infinity.automation.browser_controller import (
    BrowserKind,
    BrowserProfile,
    discover_browser_profiles,
    profile_implies_email,
    resolve_browser_profile,
)
from infinity.automation.file_controller import builtin_folder_aliases
from infinity.automation.workflow_engine import WorkflowStore

TargetKind = Literal["app", "folder", "website", "gmail", "browser_profile", "workflow"]

_KIND_LABELS: dict[TargetKind, str] = {
    "app": "app",
    "folder": "folder",
    "website": "website",
    "gmail": "Gmail shortcut",
    "browser_profile": "browser profile",
    "workflow": "workflow",
}


def _norm(value: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", value.strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


class ResolvedTarget(BaseModel):
    """Concrete ToolRegistry target produced by TargetResolver."""

    kind: TargetKind
    name: str
    intent: str
    tool_name: str
    tool_params: dict[str, Any]
    exact: bool = False


class ResolutionOutcome(BaseModel):
    """Outcome of resolving a natural-language open target."""

    status: Literal["matched", "ambiguous", "not_found"]
    target: ResolvedTarget | None = None
    candidates: list[ResolvedTarget] = Field(default_factory=list)
    message: str = ""


class TargetResolver:
    """Resolves 'open <target>' across all registered local entities without hardcoding."""

    def __init__(
        self,
        *,
        app_store: AppStore,
        automation_store: AutomationStore,
        workflow_store: WorkflowStore,
        profile_discoverer: Callable[[], list[BrowserProfile]] = discover_browser_profiles,
        home_dir: Path | None = None,
    ) -> None:
        self._app_store = app_store
        self._automation_store = automation_store
        self._workflow_store = workflow_store
        self._profile_discoverer = profile_discoverer
        self._home_dir = home_dir

    def _match_app(self, query: str) -> ResolvedTarget | None:
        entry = self._app_store.resolve(query)
        if entry is None:
            return None
        q_variants = singular_plural_variants(query)
        exact_keys: set[str] = set()
        for candidate in (entry.name, *entry.aliases):
            exact_keys |= singular_plural_variants(candidate)
        return ResolvedTarget(
            kind="app",
            name=entry.name,
            intent="open_app",
            tool_name="open_application",
            tool_params={"app_name": entry.name},
            exact=bool(q_variants & exact_keys),
        )

    def _match_folder(self, query: str) -> ResolvedTarget | None:
        q_variants = singular_plural_variants(query)
        bm = self._automation_store.resolve_folder_bookmark(query)
        if bm is not None:
            exact_keys: set[str] = set()
            for candidate in (bm.name, *bm.aliases):
                exact_keys |= singular_plural_variants(candidate)
            return ResolvedTarget(
                kind="folder",
                name=bm.name,
                intent="open_folder",
                tool_name="open_folder",
                tool_params={"path": bm.path},
                exact=bool(q_variants & exact_keys),
            )

        aliases = builtin_folder_aliases(self._home_dir)
        for variant in q_variants:
            if variant in aliases:
                return ResolvedTarget(
                    kind="folder",
                    name=variant.title(),
                    intent="open_folder",
                    tool_name="open_folder",
                    tool_params={"path": variant},
                    exact=True,
                )
        return None

    def _match_website(self, query: str) -> ResolvedTarget | None:
        bm = self._automation_store.resolve_website_bookmark(query)
        if bm is None:
            return None
        q_variants = singular_plural_variants(query)
        exact_keys: set[str] = set()
        for candidate in (bm.name, *bm.aliases):
            exact_keys |= singular_plural_variants(candidate)
        return ResolvedTarget(
            kind="website",
            name=bm.name,
            intent="open_website",
            tool_name="open_url",
            tool_params={
                "url": bm.url,
                "browser": bm.browser,
                "profile_directory": bm.profile_directory,
            },
            exact=bool(q_variants & exact_keys),
        )

    def _match_gmail_shortcut(self, query: str) -> ResolvedTarget | None:
        sc = self._automation_store.resolve_gmail_shortcut(query)
        if sc is None:
            return None
        q_variants = singular_plural_variants(query)
        exact_keys: set[str] = set()
        for candidate in (sc.id, sc.name, *sc.aliases):
            exact_keys |= singular_plural_variants(candidate)
        return ResolvedTarget(
            kind="gmail",
            name=sc.name,
            intent="open_gmail",
            tool_name="open_gmail_account",
            tool_params={"shortcut_name": sc.name},
            exact=bool(q_variants & exact_keys),
        )

    def _match_browser_profile(
        self,
        query: str,
        *,
        prefer_email: bool = False,
        browser_hint: BrowserKind | None = None,
    ) -> ResolvedTarget | None:
        profiles = self._profile_discoverer()
        prof = resolve_browser_profile(query, profiles, browser=browser_hint)
        if prof is None:
            return None

        q_norm = _norm(query)
        name_norm = _norm(prof.display_name)
        name_tokens = set(name_norm.split())
        q_tokens = set(q_norm.split())
        is_exact = (
            q_norm == name_norm
            or q_norm == _norm(prof.directory)
            or (bool(q_tokens) and q_tokens.issubset(name_tokens))
        )

        open_as_gmail = prefer_email or profile_implies_email(prof)
        if open_as_gmail:
            return ResolvedTarget(
                kind="gmail",
                name=prof.display_name,
                intent="open_gmail",
                tool_name="open_gmail_account",
                tool_params={
                    "account_index": 0,
                    "browser": prof.browser,
                    "profile_directory": prof.directory,
                },
                exact=is_exact,
            )

        return ResolvedTarget(
            kind="browser_profile",
            name=prof.display_name,
            intent="open_profile",
            tool_name="open_browser_profile",
            tool_params={
                "browser": prof.browser,
                "profile_directory": prof.directory,
                "urls": [],
            },
            exact=is_exact,
        )

    def _match_workflow(self, query: str) -> ResolvedTarget | None:
        wf = self._workflow_store.resolve_workflow(query)
        if wf is None:
            return None
        q_variants = singular_plural_variants(query)
        exact_keys: set[str] = set()
        for candidate in (wf.id, wf.name, *wf.aliases):
            exact_keys |= singular_plural_variants(candidate)
        return ResolvedTarget(
            kind="workflow",
            name=wf.name,
            intent="run_workflow",
            tool_name="run_workflow",
            tool_params={"workflow": wf.id},
            exact=bool(q_variants & exact_keys),
        )

    def resolve(
        self,
        query: str,
        *,
        hint: TargetKind | None = None,
        prefer_email: bool = False,
        browser_hint: BrowserKind | None = None,
    ) -> ResolutionOutcome:
        """Resolve a user target query cleanly across all registered local entities."""
        cleaned = query.strip()
        if not cleaned:
            return ResolutionOutcome(status="not_found", message="Please specify what to open.")

        if hint == "app":
            hit = self._match_app(cleaned)
            return self._single_outcome(hit, f"I couldn't find an app called {cleaned}.")
        if hint == "folder":
            hit = self._match_folder(cleaned)
            return self._single_outcome(hit, f"I couldn't find a folder called {cleaned}.")
        if hint == "website":
            hit = self._match_website(cleaned)
            return self._single_outcome(
                hit, f"I couldn't find a website bookmark called {cleaned}."
            )
        if hint == "workflow":
            hit = self._match_workflow(cleaned)
            return self._single_outcome(hit, f"I couldn't find a workflow called {cleaned}.")
        if hint == "gmail":
            sc = self._match_gmail_shortcut(cleaned)
            if sc is not None:
                return ResolutionOutcome(status="matched", target=sc, candidates=[sc])
            prof = self._match_browser_profile(
                cleaned, prefer_email=True, browser_hint=browser_hint
            )
            return self._single_outcome(
                prof,
                f"I couldn't find a Gmail shortcut or browser profile matching '{cleaned}'.",
            )
        if hint == "browser_profile":
            prof = self._match_browser_profile(
                cleaned, prefer_email=prefer_email, browser_hint=browser_hint
            )
            return self._single_outcome(
                prof,
                f"I couldn't find a Chrome or Edge profile named '{cleaned}'.",
            )

        # Generic "open <X>" — inspect all entity types.
        all_hits: list[ResolvedTarget] = []
        for candidate in (
            self._match_app(cleaned),
            self._match_folder(cleaned),
            self._match_website(cleaned),
            self._match_gmail_shortcut(cleaned),
            self._match_browser_profile(
                cleaned, prefer_email=prefer_email, browser_hint=browser_hint
            ),
            self._match_workflow(cleaned),
        ):
            if candidate is not None:
                all_hits.append(candidate)

        if not all_hits:
            return ResolutionOutcome(
                status="not_found",
                message=(
                    f"I couldn't find an app, folder, website, profile, or workflow "
                    f"called {cleaned}."
                ),
            )

        exact_hits = [h for h in all_hits if h.exact]
        if len(exact_hits) == 1:
            return ResolutionOutcome(status="matched", target=exact_hits[0], candidates=exact_hits)

        if len(exact_hits) > 1:
            # Prefer a saved Gmail shortcut over an identically named Chrome profile.
            non_dup = self._dedupe_gmail_vs_profile(exact_hits)
            if len(non_dup) == 1:
                return ResolutionOutcome(status="matched", target=non_dup[0], candidates=non_dup)
            kinds = " or ".join(f"{h.name} {_KIND_LABELS[h.kind]}" for h in non_dup[:3])
            return ResolutionOutcome(
                status="ambiguous",
                candidates=non_dup,
                message=f"I found multiple matches for '{cleaned}'. Say 'open {kinds}'.",
            )

        # Single fuzzy match wins cleanly; multiple fuzzy matches prefer app/folder/website order.
        return ResolutionOutcome(status="matched", target=all_hits[0], candidates=all_hits)

    @staticmethod
    def _dedupe_gmail_vs_profile(hits: list[ResolvedTarget]) -> list[ResolvedTarget]:
        has_saved_gmail = any(h.kind == "gmail" and "shortcut_name" in h.tool_params for h in hits)
        if has_saved_gmail:
            return [h for h in hits if h.kind != "browser_profile"]
        return hits

    @staticmethod
    def _single_outcome(target: ResolvedTarget | None, not_found_msg: str) -> ResolutionOutcome:
        if target is None:
            return ResolutionOutcome(status="not_found", message=not_found_msg)
        return ResolutionOutcome(status="matched", target=target, candidates=[target])
