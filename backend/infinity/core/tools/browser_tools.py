"""Allowlisted tools for Chrome/Edge profile launching, URLs, and Gmail account shortcuts."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel, Field

from infinity.automation.automation_store import AutomationStore
from infinity.automation.browser_controller import (
    BrowserController,
    BrowserKind,
    BrowserProfile,
    discover_browser_profiles,
    resolve_browser_profile,
)
from infinity.core.tool_registry import Tool, ToolResult


class OpenBrowserProfileParams(BaseModel):
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None
    urls: list[str] = Field(default_factory=list)


class OpenBrowserProfileTool(Tool):
    name = "open_browser_profile"
    description = "Open Google Chrome or Microsoft Edge with a specific profile and optional URLs."
    params_model = OpenBrowserProfileParams

    def __init__(self, controller: BrowserController) -> None:
        self._controller = controller

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, OpenBrowserProfileParams)
        res = self._controller.open_profile(
            params.browser,
            profile_directory=params.profile_directory,
            urls=params.urls,
        )
        return ToolResult(success=res.success, message=res.message, data=res.model_dump())


class OpenUrlParams(BaseModel):
    url: str = Field(min_length=1)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None


class OpenUrlTool(Tool):
    name = "open_url"
    description = "Open a validated http/https URL or saved website bookmark in Chrome or Edge."
    params_model = OpenUrlParams

    def __init__(
        self,
        controller: BrowserController,
        store: AutomationStore | None = None,
    ) -> None:
        self._controller = controller
        self._store = store

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, OpenUrlParams)
        url = params.url
        browser = params.browser
        profile = params.profile_directory
        if self._store is not None and not url.lower().startswith(("http://", "https://")):
            bookmark = self._store.resolve_website_bookmark(url)
            if bookmark is not None:
                url = bookmark.url
                browser = bookmark.browser
                if profile is None:
                    profile = bookmark.profile_directory
        res = self._controller.open_profile(
            browser,
            profile_directory=profile,
            urls=[url],
        )
        return ToolResult(success=res.success, message=res.message, data=res.model_dump())


class OpenGmailParams(BaseModel):
    shortcut_name: str | None = None
    account_index: int | None = Field(default=None, ge=0, le=20)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None


class OpenGmailTool(Tool):
    name = "open_gmail_account"
    description = "Open a Gmail account shortcut or mail/u/N index in Chrome or Edge."
    params_model = OpenGmailParams

    def __init__(
        self,
        controller: BrowserController,
        store: AutomationStore | None = None,
        *,
        profile_discoverer: Callable[[], list[BrowserProfile]] = discover_browser_profiles,
    ) -> None:
        self._controller = controller
        self._store = store
        self._profile_discoverer = profile_discoverer

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, OpenGmailParams)
        browser: BrowserKind = params.browser
        profile = params.profile_directory
        account_index = params.account_index

        if params.shortcut_name:
            if self._store is not None:
                shortcut = self._store.resolve_gmail_shortcut(params.shortcut_name)
                if shortcut is not None:
                    res = self._controller.open_gmail(
                        account_index=shortcut.account_index,
                        browser=shortcut.browser,
                        profile_directory=shortcut.profile_directory,
                    )
                    msg = f"Opened {shortcut.name}." if res.success else res.message
                    return ToolResult(success=res.success, message=msg, data=res.model_dump())

            # Dynamically match live Chrome/Edge profile by name or email (never hardcoded).
            matched_profile = resolve_browser_profile(
                params.shortcut_name,
                self._profile_discoverer(),
            )
            if matched_profile is not None:
                res = self._controller.open_gmail(
                    account_index=0,
                    browser=matched_profile.browser,
                    profile_directory=matched_profile.directory,
                )
                msg = (
                    f"Opened Gmail for {matched_profile.display_name}."
                    if res.success
                    else res.message
                )
                return ToolResult(success=res.success, message=msg, data=res.model_dump())

            return ToolResult(
                success=False,
                message=(
                    f"I couldn't find a Gmail shortcut or browser profile named "
                    f"'{params.shortcut_name}'."
                ),
            )

        res = self._controller.open_gmail(
            account_index=account_index if account_index is not None else 0,
            browser=browser,
            profile_directory=profile,
        )
        return ToolResult(success=res.success, message=res.message, data=res.model_dump())
