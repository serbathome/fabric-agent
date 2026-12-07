import os

from agent_framework import Agent, MCPStreamableHTTPTool
from agent_framework.foundry import FoundryChatClient
from agent_framework_foundry_hosting import ResponsesHostServer
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()

class FabricMCPTool(MCPStreamableHTTPTool):
    async def _ensure_connected(self) -> None:
        pass


credential = DefaultAzureCredential()
fabric_core_mcp_server = FabricMCPTool(
    name="fabric",
    url="https://api.fabric.microsoft.com/v1/mcp/core",
    load_prompts=False,
    header_provider=lambda _: {
        "Authorization": (
            f"Bearer {credential.get_token('https://api.fabric.microsoft.com/.default').token}"
        )
    },
)
fabric_iq_mcp_server = FabricMCPTool(
    name="FabricIQ",
    url="https://fabriciq.svc.cloud.microsoft/v1/mcp/fabriciq",
    load_prompts=False,
    header_provider=lambda _: {
        "Authorization": (
            f"Bearer {credential.get_token('https://api.fabric.microsoft.com/.default').token}"
        )
    },
)


def main():
    model_name = os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME") or os.getenv("FOUNDRY_MODEL_NAME")
    if not model_name:
        raise RuntimeError(
            "Model deployment name is not configured. Set "
            "AZURE_AI_MODEL_DEPLOYMENT_NAME or FOUNDRY_MODEL_NAME."
        )

    client = FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=model_name,
        credential=credential,
    )

    agent = Agent(
        client=client,
        instructions="You are a friendly assistant. Keep your answers brief.",
        tools=[fabric_core_mcp_server, fabric_iq_mcp_server],
        default_options={"store": False},
    )

    server = ResponsesHostServer(agent)
    server.run()


if __name__ == "__main__":
    main()
