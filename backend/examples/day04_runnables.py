"""Offline examples using only local functions and synthetic messages."""
import asyncio

from langchain_core.messages import AIMessage
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, PromptTemplate
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough
from pydantic import BaseModel, Field

from backend.services.langchain_foundation import local_execution


def double(value: int) -> int:
    return value * 2


async def main():
    with local_execution():
        config = {"callbacks": [], "run_name": "offline_lesson", "tags": ["lesson"],
                  "metadata": {"chapter": 3}, "max_concurrency": 2}
        twice = RunnableLambda(double)
        parse = RunnableLambda(int)
        label = RunnableLambda(lambda value: f"result={value}")
        sequence = parse | twice | label
        print(twice.invoke(5, config), sequence.invoke(" 5 ", config))
        print(await twice.ainvoke(3, config))
        print(sequence.batch(["3", "1"], config))
        print(await sequence.abatch(["2", "4"], config))
        outcomes = sequence.batch(["bad", "2"], config, return_exceptions=True)
        print(type(outcomes[0]).__name__, outcomes[1])
        branches = RunnableParallel(original=RunnablePassthrough(), doubled=twice)
        print(branches.invoke(5, config))
        template = PromptTemplate.from_template("For {audience}: {source}").partial(audience="engineers")
        print(template.invoke({"source": "{raw} 🌊"}, config).to_string())
        chat = ChatPromptTemplate.from_messages([("system", "Write clearly."), ("human", "{source}")])
        print([(m.type, m.content) for m in chat.invoke({"source": "{raw} 🌊"}, config).to_messages()])
        print(StrOutputParser().invoke(AIMessage("Draft"), config))
        data = JsonOutputParser().invoke(AIMessage('{"score": 8}'), config)
        print(Score.model_validate(data).score)


class Score(BaseModel):
    score: int = Field(strict=True, ge=1, le=10)


if __name__ == "__main__":
    asyncio.run(main())
