import os
import unittest
from unittest.mock import Mock, patch

from azure.core.credentials import AccessToken
from azure.core.exceptions import ClientAuthenticationError
from mcp import ClientSession, types

import main


class FabricMCPTests(unittest.TestCase):
    def test_request_headers_use_current_fabric_token(self):
        for server in (main.fabric_core_mcp_server, main.fabric_iq_mcp_server):
            with self.subTest(server=server.name), patch.object(main.credential, "get_token") as get_token:
                get_token.side_effect = [
                    AccessToken("first-token", 0),
                    AccessToken("refreshed-token", 0),
                ]
                provider = server._header_provider
                assert provider is not None
                self.assertEqual(provider({}), {"Authorization": "Bearer first-token"})
                self.assertEqual(provider({}), {"Authorization": "Bearer refreshed-token"})
                self.assertEqual(get_token.call_count, 2)
                get_token.assert_called_with("https://api.fabric.microsoft.com/.default")

    def test_authentication_errors_are_not_hidden(self):
        for server in (main.fabric_core_mcp_server, main.fabric_iq_mcp_server):
            with (
                self.subTest(server=server.name),
                patch.object(
                    main.credential,
                    "get_token",
                    side_effect=ClientAuthenticationError("Fabric sign-in required"),
                ),
            ):
                provider = server._header_provider
                assert provider is not None
                with self.assertRaisesRegex(ClientAuthenticationError, "Fabric sign-in required"):
                    provider({})

    def test_main_attaches_global_mcp_server(self):
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_AI_MODEL_DEPLOYMENT_NAME": "test-model",
                    "FOUNDRY_PROJECT_ENDPOINT": "https://example.test/api/projects/test",
                },
            ),
            patch.object(main, "FoundryChatClient") as chat_client,
            patch.object(main, "Agent") as agent,
            patch.object(main, "ResponsesHostServer") as host,
        ):
            main.main()

            self.assertEqual(
                agent.call_args.kwargs["tools"],
                [main.fabric_core_mcp_server, main.fabric_iq_mcp_server],
            )
            self.assertIs(chat_client.call_args.kwargs["credential"], main.credential)
            self.assertEqual(agent.call_args.kwargs["default_options"], {"store": False})
            host.assert_called_once_with(agent.return_value)
            host.return_value.run.assert_called_once_with()


class FabricMCPDiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovers_tools_when_fabric_rejects_ping(self):
        session = Mock(spec=ClientSession)
        session.send_ping.side_effect = RuntimeError("Unsupported MCP method: ping")
        session.list_tools.return_value = types.ListToolsResult(
            tools=[types.Tool(name="list_workspaces", inputSchema={"type": "object"})]
        )
        tool = main.FabricMCPTool(
            name="fabric",
            url=main.fabric_core_mcp_server.url,
            session=session,
            load_prompts=False,
        )
        with patch.object(
            tool,
            "_reconnect_without_loading",
            side_effect=RuntimeError("Unexpected reconnect"),
        ):
            await tool.load_tools()

        self.assertEqual([function.name for function in tool.functions], ["list_workspaces"])
        session.send_ping.assert_not_awaited()
        session.list_tools.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
