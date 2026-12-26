"""Build the starter flows in Langflow from its installed components."""
import copy
import json

import lf

E = lf.env()
OLLAMA = {"base_url": "http://host.docker.internal:11434"}
EMBED = "ext:ollama:OllamaEmbeddingsComponent@official"
if E["MODEL_PROVIDER"] == "anthropic":
    CHAT = "ext:anthropic:AnthropicModelComponent@official"
    CHAT_VALUES = {"model_name": E["ANTHROPIC_MODEL"], "api_key": "ANTHROPIC_API_KEY", "max_tokens": 1024}
else:
    CHAT = "LocalChatModel"  # custom component: thinking off, output limit
    CHAT_VALUES = {**OLLAMA, "model_name": E["OLLAMA_MODEL"]}
catalog = {n: c for group in lf.call("/api/v1/all").values() if isinstance(group, dict) for n, c in group.items() if isinstance(c, dict) and "template" in c}


def custom(filename):
    code = (lf.ROOT / "infra/langflow/components/workspace" / filename).read_text()
    return lf.call("/api/v1/custom_component", {"code": code})["data"]


if CHAT == "LocalChatModel":
    catalog[CHAT] = custom("local_chat_model.py")


def handle(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).replace('"', "œ")


class Flow:
    def __init__(self, name, endpoint, description):
        self.meta = {"name": name, "endpoint_name": endpoint, "description": description}
        self.nodes, self.edges = {}, []

    def node(self, node_id, kind, pos, values=None, spec=None, output=None):
        spec = copy.deepcopy(spec or catalog[kind])
        for key, value in (values or {}).items():
            spec["template"][key]["value"] = value
            if value == "ANTHROPIC_API_KEY":  # read from Langflow's encrypted global variable
                spec["template"][key]["load_from_db"] = True
        if kind == "Prompt Template":
            checked = lf.call("/api/v1/validate/prompt", {"name": "template", "template": values["template"], "frontend_node": spec})
            spec = checked["frontend_node"]
        data = {"id": node_id, "type": kind, "node": spec}
        if output:
            data["selected_output"] = output
        self.nodes[node_id] = {"id": node_id, "type": "genericNode", "position": {"x": pos[0], "y": pos[1]}, "data": data}
        return self

    def edge(self, source, output, target, field):
        s, t = self.nodes[source]["data"], self.nodes[target]["data"]
        out = next(o for o in s["node"]["outputs"] if o["name"] == output)
        f = t["node"]["template"][field]
        sh = {"dataType": s["type"], "id": source, "name": output, "output_types": out["types"]}
        th = {"fieldName": field, "id": target, "inputTypes": f.get("input_types"), "type": f["type"]}
        self.edges.append({"id": f"{source}-{output}-{target}-{field}", "source": source, "target": target, "sourceHandle": handle(sh), "targetHandle": handle(th), "data": {"sourceHandle": sh, "targetHandle": th}})
        return self

    def save(self):
        data = {"nodes": list(self.nodes.values()), "edges": self.edges, "viewport": {"x": 0, "y": 0, "zoom": 0.6}}
        print(lf.save({**self.meta, "data": data}), self.meta["endpoint_name"])


def main():
    f = Flow("Starter: Simple chat", "starter-simple-chat", "Input, prompt, model and output.")
    f.node("ChatInput-chat1", "ChatInput", (0, 200))
    f.node("Prompt-chat1", "Prompt Template", (400, 100), {"template": "You are a helpful assistant. Answer briefly.\n\nQuestion: {question}"})
    f.node("Model-chat1", CHAT, (800, 100), CHAT_VALUES, output="text_output")
    f.node("ChatOutput-chat1", "ChatOutput", (1200, 200))
    f.edge("ChatInput-chat1", "message", "Prompt-chat1", "question").edge("Prompt-chat1", "prompt", "Model-chat1", "input_value").edge("Model-chat1", "text_output", "ChatOutput-chat1", "input_value").save()

    f = Flow("Starter: Tool agent", "starter-tool-agent", "Agent with a calculator and a current-date tool.")
    f.node("ChatInput-tool1", "ChatInput", (0, 200))
    f.node("Model-tool1", CHAT, (0, 500), CHAT_VALUES, output="model_output")
    f.node("Agent-tool1", "Agent", (500, 200), {"add_calculator_tool": True, "add_current_date_tool": True, "max_iterations": 6, "system_prompt": "You are a helpful assistant. Always use the calculator tool for arithmetic and the current date tool for dates."})
    f.node("ChatOutput-tool1", "ChatOutput", (1000, 200))
    f.edge("ChatInput-tool1", "message", "Agent-tool1", "input_value").edge("Model-tool1", "model_output", "Agent-tool1", "model").edge("Agent-tool1", "response", "ChatOutput-tool1", "input_value").save()

    f = Flow("Starter: Document Q&A", "starter-document-qa", "Upload a document, then ask about it. Answers list their sources.")
    f.node("ChatInput-doc1", "ChatInput", (0, 0))
    f.node("File-doc1", "File", (0, 300))
    f.node("Split-doc1", "SplitText", (400, 300), {"chunk_size": 600, "chunk_overlap": 80, "separator": "\n"})
    f.node("Embed-doc1", EMBED, (400, 700), {**OLLAMA, "model_name": E["OLLAMA_EMBED_MODEL"]})
    f.node("Search-doc1", "LocalVectorSearch", (800, 300), spec=custom("local_vector_search.py"))
    f.node("Prompt-doc1", "Prompt Template", (1200, 0), {"template": "Answer the question using only the context. If the answer is not there, say you don't know.\n\nContext:\n{context}\n\nQuestion: {question}"})
    f.node("Model-doc1", CHAT, (1600, 0), CHAT_VALUES, output="text_output")
    f.node("Join-doc1", "Prompt Template", (2000, 200), {"template": "{answer}\n\nSources:\n{sources}"})
    f.node("ChatOutput-doc1", "ChatOutput", (2400, 200))
    f.edge("File-doc1", "message", "Split-doc1", "data_inputs").edge("Split-doc1", "dataframe", "Search-doc1", "chunks")
    f.edge("Embed-doc1", "embeddings", "Search-doc1", "embedding").edge("ChatInput-doc1", "message", "Search-doc1", "query")
    f.edge("Search-doc1", "context", "Prompt-doc1", "context").edge("ChatInput-doc1", "message", "Prompt-doc1", "question")
    f.edge("Prompt-doc1", "prompt", "Model-doc1", "input_value").edge("Model-doc1", "text_output", "Join-doc1", "answer")
    f.edge("Search-doc1", "sources", "Join-doc1", "sources").edge("Join-doc1", "prompt", "ChatOutput-doc1", "input_value").save()

    f = Flow("Example: LangGraph agent", "example-langgraph-agent", "Calls the LangGraph agent. Start it first with: make chat")
    f.node("ChatInput-lg1", "ChatInput", (0, 0)).node("Agent-lg1", "LangGraphAgent", (400, 0), spec=custom("langgraph_agent.py")).node("ChatOutput-lg1", "ChatOutput", (800, 0))
    f.edge("ChatInput-lg1", "message", "Agent-lg1", "message").edge("Agent-lg1", "reply", "ChatOutput-lg1", "input_value").save()


if __name__ == "__main__":
    main()
