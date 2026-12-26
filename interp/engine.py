"""Read what happens inside the local Qwen model, using the weights Ollama already has. Nothing is downloaded or changed."""
import json
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
from mlx_lm.models.base import create_attention_mask
from mlx_lm.models.qwen3_5 import TextModel, TextModelArgs
from tokenizers import Tokenizer

STORE = Path.home() / ".ollama/models"


def load(name="qwen3.5", tag="4b"):
    layers = json.loads((STORE / f"manifests/registry.ollama.ai/library/{name}/{tag}").read_text())["layers"]
    blob = {x["name"]: STORE / "blobs" / x["digest"].replace(":", "-") for x in layers if x.get("name")}
    config = json.loads(blob["config.json"].read_text())
    if config.get("model_type") != "qwen3_5":
        raise ValueError(f"Only qwen3_5 models are supported, not {config.get('model_type')}")
    weights, drop = {}, len("language_model.")
    for key, path in blob.items():
        if key.startswith("language_model.") and "mtp." not in key:
            for k, v in mx.load(str(path), format="safetensors").items():
                weights[k[drop:].replace(".weight.scale", ".scales")] = v
    text = config["text_config"]
    model = TextModel(TextModelArgs.from_dict({**text, "tie_word_embeddings": config["tie_word_embeddings"]}))
    nn.quantize(model, group_size=16, bits=4, mode="nvfp4", class_predicate=lambda path, m: f"{path}.scales" in weights)
    model.load_weights(list(weights.items()))  # strict: fails if any weight is missing or left over
    model.eval()
    mx.eval(model.parameters())
    return Inside(model, Tokenizer.from_file(str(blob["tokenizer.json"])))


class Inside:
    def __init__(self, model, tokenizer):
        self.m, self.tok = model, tokenizer
        self.layers = model.model.layers

    def encode(self, question):
        # the same chat format Ollama uses with thinking turned off
        return self.tok.encode(f"<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n", add_special_tokens=False).ids

    def word(self, i):
        return self.tok.decode([int(i)], skip_special_tokens=False)

    def unembed(self, h):
        return self.m.model.embed_tokens.as_linear(self.m.model.norm(h)).astype(mx.float32)

    def run(self, ids, keep=False, skip=None, embeddings=None):
        """One pass. keep: also return the state after every layer. skip: leave out one layer."""
        h = self.m.model.embed_tokens(mx.array([ids])) if embeddings is None else embeddings
        mask, states = create_attention_mask(h, None), []
        for i, layer in enumerate(self.layers):
            if i != skip:
                h = layer(h, mask=None if layer.is_linear else mask)
            if keep:
                states.append(h)
        return (h, states) if keep else h

    def top(self, logits, n=5):
        p = mx.softmax(logits)
        best = mx.argsort(-p)[:n].tolist()
        return [{"id": i, "word": self.word(i), "p": p[i].item()} for i in best]

    def attention(self, layer, x):
        """How much the last position reads from each earlier one, per head. Same maths as the layer itself."""
        a, (B, L, _) = layer.self_attn, x.shape
        x = layer.input_layernorm(x)
        q = mx.split(a.q_proj(x).reshape(B, L, a.num_attention_heads, -1), 2, axis=-1)[0]
        q = a.rope(a.q_norm(q).transpose(0, 2, 1, 3))
        k = a.rope(a.k_norm(a.k_proj(x).reshape(B, L, a.num_key_value_heads, -1)).transpose(0, 2, 1, 3))
        k = mx.repeat(k, a.num_attention_heads // a.num_key_value_heads, axis=1)
        return mx.softmax((q[:, :, -1:] @ k.transpose(0, 1, 3, 2)).astype(mx.float32) * a.scale, axis=-1)[0, :, 0]

    def answer(self, question, limit=30):
        """Write a reply, always taking the likeliest word, and keep the runners-up."""
        ids, out, cache = self.encode(question), [], self.m.make_cache()
        logits = self.m(mx.array([ids]), cache=cache)[0, -1]
        while len(out) < limit:
            best = self.top(logits.astype(mx.float32), 5)
            if best[0]["word"] in ("<|im_end|>", "<|endoftext|>"):
                break
            out.append(best)
            logits = self.m(mx.array([[best[0]["id"]]]), cache=cache)[0, -1]
        return out

    def inspect(self, question, written=()):
        """How the word after `written` was chosen."""
        prompt = self.encode(question)
        ids = prompt + list(written)
        h, states = self.run(ids, keep=True)
        answer = self.top(self.unembed(h[0, -1]), 5)
        target = answer[0]["id"]
        chance = lambda out: mx.softmax(self.unembed(out[:, -1]), axis=-1)[:, target].tolist()
        layers = []
        for i, s in enumerate(states):
            logits = self.unembed(s[0, -1])
            p = mx.softmax(logits)
            layers.append({"layer": i + 1, "attention": not self.layers[i].is_linear, "top": self.top(logits, 3), "p": p[target].item(), "rank": int((p > p[target]).sum().item()) + 1})
        # Cause, not just correlation: leave out one layer, or blank one word, and see what happens to the answer.
        for i, row in enumerate(layers):
            row["without"] = chance(self.run(ids, skip=i))[0]
        end = prompt.index(self.tok.token_to_id("<|im_end|>"))
        spots = list(range(3, end)) + list(range(len(prompt), len(ids)))  # the question and the reply so far, not the chat markers
        table = self.m.model.embed_tokens.weight
        blank = mx.mean(table[::97].astype(mx.float32), axis=0).astype(table.dtype)
        base, words = self.m.model.embed_tokens(mx.array(ids)), []
        for start in range(0, len(spots), 8):
            group = spots[start:start + 8]
            batch = mx.stack([mx.where((mx.arange(len(ids)) == i)[:, None], blank, base) for i in group])
            words += [{"word": self.word(ids[i]), "without": p} for i, p in zip(group, chance(self.run(ids, embeddings=batch)))]
        maps = []
        for i, layer in enumerate(self.layers):
            if not layer.is_linear:
                mean = self.attention(layer, states[i - 1]).mean(axis=0).tolist()
                maps.append({"layer": i + 1, "words": [mean[j] for j in spots], "markers": 1 - sum(mean[j] for j in spots)})
        return {"answer": answer, "layers": layers, "words": words, "attention": maps}
