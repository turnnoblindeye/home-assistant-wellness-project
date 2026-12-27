"""Exercise the integration against Home Assistant with synthetic HTTP responses."""

from types import MappingProxyType
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlparse

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.wellness_project import (
    API,
    DOMAIN,
    RESOURCE,
    async_read_steps,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.wellness_project import button, sensor
from custom_components.wellness_project.config_flow import WellnessProjectFlow


def response(payload, status=200):
    """Provide an aiohttp context manager without making network requests."""
    reply = MagicMock(status=status)
    reply.__aenter__.return_value = reply
    reply.json = AsyncMock(return_value=payload)
    return reply


def chart(steps=4400, goal=None):
    """Use the server's resolved daily count with a disabled goal."""
    return {
        "result": {
            "structuredContent": {
                "kind": "steps",
                "range": "7d",
                "points": [
                    {"date": "2026-11-01", "isToday": False, "steps": 8900},
                    {"date": "2026-11-02", "isToday": True, "steps": steps},
                ],
                "target": goal,
            }
        }
    }


class WellnessProjectTests(IsolatedAsyncioTestCase):
    """Check authorization and the data shared between the entities."""

    async def asyncSetUp(self):
        self.hass = HomeAssistant(".")
        self.hass.config_entries = MagicMock()
        self.hass.config.components.add("my")
        self.addCleanup(self.hass.import_executor.shutdown)
        self.flow = WellnessProjectFlow()
        self.flow.hass = self.hass
        self.flow.flow_id = "setup"
        self.flow.context = {"source": "user"}
        self.flow.handler = DOMAIN
        self.http = MagicMock()
        self.http.post.return_value = response({"client_id": "registered"}, 201)
        self.enterContext(
            patch(
                "custom_components.wellness_project.config_flow.async_get_clientsession",
                return_value=self.http,
            )
        )

    async def test_browser_consent_and_token_rotation(self):
        auth = await self.flow.async_step_user()
        query = parse_qs(urlparse(auth["url"]).query)
        self.assertEqual(query["scope"], ["mcp.readonly"])
        self.assertEqual(query["resource"], [RESOURCE])
        self.assertEqual(query["client_id"], ["registered"])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["redirect_uri"], ["https://my.home-assistant.io/redirect/oauth"])
        registration = self.http.post.call_args.kwargs["json"]
        self.assertEqual(registration["redirect_uris"], query["redirect_uri"])
        self.assertEqual(registration["token_endpoint_auth_method"], "none")
        self.assertEqual(self.http.post.call_args.args[0], f"{API}/oauth/register")
        await self.flow.async_step_auth(
            {"code": "test-code", "state": {"redirect_uri": query["redirect_uri"][0]}}
        )
        token = {"access_token": "first", "refresh_token": "rotate", "expires_in": 3600}
        with patch(
            "homeassistant.helpers.oauth2.async_token_request", return_value=token
        ) as exchange:
            created = await self.flow.async_step_creation()
            body = exchange.call_args.args[2]
            self.assertEqual(body["client_id"], "registered")
            self.assertNotIn("client_secret", body)
            challenge = self.flow.flow_impl.compute_code_challenge(body["code_verifier"])
            self.assertEqual(query["code_challenge"], [challenge])
            self.assertEqual(created["data"]["client_id"], "registered")
            self.assertEqual(created["data"]["token"]["access_token"], "first")
            exchange.return_value = {**token, "access_token": "second", "refresh_token": "new"}
            rotated = await self.flow.flow_impl.async_refresh_token(token)
            self.assertEqual(exchange.call_args.args[2]["refresh_token"], "rotate")
            self.assertEqual(rotated["refresh_token"], "new")

    async def test_invalid_registration_and_insecure_callback(self):
        self.http.post.return_value = response({})
        self.assertEqual((await self.flow.async_step_user())["reason"], "cannot_connect")
        self.hass.config.components.remove("my")
        self.assertEqual((await self.flow.async_step_user())["reason"], "callback_required")
        self.http.post.assert_called_once()

    async def test_button_reads_both_sensors_only_on_demand(self):
        entry = ConfigEntry(
            version=1,
            minor_version=1,
            domain=DOMAIN,
            title="Wellness Project",
            source="user",
            data={"client_id": "registered", "token": {"access_token": "test"}},
            options={},
            discovery_keys=MappingProxyType({}),
            unique_id=None,
            subentries_data=None,
        )
        manager = self.hass.config_entries
        manager.async_forward_entry_setups = AsyncMock()
        manager.async_unload_platforms = AsyncMock(return_value=True)
        with patch(
            "custom_components.wellness_project.OAuth2Session.async_request",
            return_value=response(chart()),
        ) as request:
            await async_setup_entry(self.hass, entry)
            self.addAsyncCleanup(entry.runtime_data.async_shutdown)
            entities = []
            await sensor.async_setup_entry(self.hass, entry, entities.extend)
            await button.async_setup_entry(self.hass, entry, entities.extend)
            steps, goal, refresh = entities
            self.assertEqual(len({item.unique_id for item in entities}), 3)
            self.assertEqual(steps.device_info, refresh.device_info)
            self.assertIsNone(steps.native_value)
            self.assertIsNone(entry.runtime_data.update_interval)
            request.assert_not_awaited()
            await refresh.async_press()
            request.assert_awaited_once()
            self.assertEqual(request.call_args.args, ("POST", RESOURCE))
            self.assertFalse(request.call_args.kwargs["allow_redirects"])
            self.assertEqual(
                request.call_args.kwargs["json"]["params"],
                {"name": "show_chart", "arguments": {"chart": "steps", "range": "7d"}},
            )
            self.assertEqual(steps.native_value, 4400)
            self.assertEqual(steps.extra_state_attributes, {"measurement_date": "2026-11-02"})
            self.assertIsNone(goal.native_value)
            self.assertTrue(await async_unload_entry(self.hass, entry))

    async def test_zero_and_missing_are_distinct(self):
        for steps in (0, None):
            session = AsyncMock()
            session.async_request.return_value = response(chart(steps, 5000))
            self.assertEqual(
                await async_read_steps(session),
                {"date": "2026-11-02", "steps": steps, "goal": 5000},
            )

    async def test_failed_reads_do_not_expose_payloads_or_use_previous_days(self):
        previous_only = chart()
        previous_only["result"]["structuredContent"]["points"].pop()
        for status, payload, error in (
            (401, {}, ConfigEntryAuthFailed),
            (403, {}, ConfigEntryAuthFailed),
            (429, {}, UpdateFailed),
            (503, {}, UpdateFailed),
            (200, {"error": {"message": "sensitive"}}, UpdateFailed),
            (200, {"result": {"isError": True}}, UpdateFailed),
            (200, {"result": {"structuredContent": {"result": "sensitive"}}}, UpdateFailed),
            (200, previous_only, UpdateFailed),
            (200, chart(True), UpdateFailed),
        ):
            session = AsyncMock()
            session.async_request.return_value = response(payload, status)
            with self.assertRaises(error) as caught:
                await async_read_steps(session)
            self.assertNotIn("sensitive", str(caught.exception))
