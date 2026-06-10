"""Loads the org's voice and standing facts from a YAML file.

The whole point of this project is that replies sound like the nonprofit
wrote them, not like a robot. That voice lives in config/org.yaml so the
person handing this off can edit it without touching any code.
"""

import os

import yaml


DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "config", "org.yaml"
)


class OrgProfile:
    def __init__(self, data):
        self.name = data.get("name", "our organization")
        self.signoff = data.get("signoff", "Warmly,\nThe Team")
        self.voice = data.get("voice", "warm, plain-spoken, and brief")
        # Standing facts the model can lean on instead of inventing things.
        # e.g. donation link, volunteer orientation schedule, address.
        self.facts = data.get("facts", {})
        self.dont = data.get("never_say", [])

    def facts_block(self):
        if not self.facts:
            return "(no standing facts provided)"
        lines = []
        for key, value in self.facts.items():
            label = key.replace("_", " ")
            lines.append(f"- {label}: {value}")
        return "\n".join(lines)


def load(path=None):
    path = path or DEFAULT_PATH
    with open(path, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return OrgProfile(data)
