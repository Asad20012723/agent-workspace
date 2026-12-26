import httpx
from lfx.custom.custom_component.component import Component
from lfx.io import MessageTextInput, Output
from lfx.schema.message import Message


class LangGraphAgent(Component):
    display_name = "LangGraph Agent"
    description = "Sends a message to the workspace's LangGraph agent through its /chat API."
    icon = "bot"
    name = "LangGraphAgent"

    inputs = [
        MessageTextInput(name="message", display_name="Message", required=True),
        MessageTextInput(name="base_url", display_name="Agent URL", value="http://host.docker.internal:8100", advanced=True),
    ]
    outputs = [Output(name="reply", display_name="Reply", method="ask")]

    async def ask(self) -> Message:
        body = {"message": self.message, "user_id": str(self.user_id or "langflow"), "tags": ["langflow"]}
        session = getattr(self.graph, "session_id", None)
        if session:
            body["session_id"] = session
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(f"{self.base_url.rstrip('/')}/chat", json=body)
        response.raise_for_status()
        return Message(text=response.json()["reply"])
