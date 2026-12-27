"""Connect a single Wellness Project account using OAuth with PKCE."""

import asyncio
from collections.abc import Mapping
import logging
from typing import Any

from aiohttp import ClientError

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import (
    AbstractOAuth2FlowHandler,
    async_get_redirect_uri,
)

from . import API, DOMAIN, NAME, RESOURCE, oauth_client

SCOPE = "mcp.readonly"


class WellnessProjectFlow(AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Register a public client for this Home Assistant callback."""

    DOMAIN = DOMAIN
    logger = logging.getLogger(__name__)

    @property
    def extra_authorize_data(self) -> dict[str, str]:
        """Bind the grant to the read-only endpoint during consent."""
        return {"resource": RESOURCE, "scope": SCOPE}

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        """Register before opening the browser so no client secret is needed."""
        try:
            redirect = async_get_redirect_uri(self.hass)
        except RuntimeError:
            return self.async_abort(reason="callback_required")
        if not redirect.startswith("https://"):
            return self.async_abort(reason="callback_required")

        try:
            async with asyncio.timeout(15):
                async with async_get_clientsession(self.hass).post(
                    f"{API}/oauth/register",
                    allow_redirects=False,
                    json={
                        "client_name": "Home Assistant",
                        "redirect_uris": [redirect],
                        "grant_types": ["authorization_code", "refresh_token"],
                        "response_types": ["code"],
                        "token_endpoint_auth_method": "none",
                        "scope": SCOPE,
                    },
                ) as response:
                    response.raise_for_status()
                    registration = await response.json()
                    client_id = registration["client_id"]
                    if not isinstance(client_id, str) or not client_id:
                        raise ValueError
        except (ClientError, TimeoutError, KeyError, TypeError, ValueError):
            return self.async_abort(reason="cannot_connect")

        self.flow_impl = oauth_client(self.hass, client_id)
        return await self.async_step_auth()

    async def async_oauth_create_entry(self, data: dict) -> ConfigFlowResult:
        """Save the registered ID for token rotation after a restart."""
        data["client_id"] = self.flow_impl.client_id
        if self.source == "reauth":
            return self.async_update_reload_and_abort(self._get_reauth_entry(), data=data)
        return self.async_create_entry(title=NAME, data=data)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Ask for confirmation before opening the sign-in page again."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict | None = None
    ) -> ConfigFlowResult:
        """Start a new browser sign-in from the frontend."""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return await self.async_step_user()
