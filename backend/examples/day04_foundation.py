"""Run: docker compose exec -T backend python -m backend.examples.day04_foundation.

No provider invocation. Configuration uses synthetic credentials temporarily;
the caller's environment is restored afterward and credentials are never printed.
"""
import json
import os
from contextlib import contextmanager

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate

from backend.services.langchain_foundation import configured_model, local_execution, to_messages
from backend.services.prompt_service import DraftPrompt


@contextmanager
def example_credentials():
    names = ("GEMINI_API_KEY", "GROQ_API_KEY")
    previous = {name: os.environ.get(name) for name in names}
    try:
        for name in names:
            os.environ[name] = "offline-example-unused"
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _examples():
    print("1. Message objects (synthetic response, no generation)")
    for message in [SystemMessage("Use supplied facts."), HumanMessage("I learned Docker."),
                    AIMessage("Docker helped me understand service networking.")]:
        print(message.type, repr(message.content))

    print("2. Exact DraftPrompt conversion")
    source = '```python\nprint("नमस्ते 🌊")\n```\n**Keep {this}.**'
    prompt = DraftPrompt("Use supplied facts.", json.dumps({"source": source}, ensure_ascii=False))
    messages = to_messages(prompt)
    assert messages[0].content == prompt.system and messages[1].content == prompt.user
    for message in messages:
        print(message.type, repr(message.content))

    print("3. Template example only; production PromptService is unchanged")
    template = ChatPromptTemplate.from_messages([
        ("system", "Explain to {audience}."), ("human", "{source}"),
    ])
    for message in template.invoke({"audience": "engineers", "source": prompt.user}).to_messages():
        print(message.type, repr(message.content))

    print("4. Construct and close writers; never invoke a provider")
    with example_credentials():
        for provider in ("gemini", "groq"):
            with configured_model(provider) as model:
                model_id = model.model if provider == "gemini" else model.model_name
                print(provider, model_id, "temperature omitted; output cap 4096; timeout 35s")


def main():
    # Template.invoke is also a runnable and can inherit external tracing flags.
    with local_execution():
        _examples()


if __name__ == "__main__":
    main()
