"""The shape of a plan, checked in code whatever the model writes.

Which agents can be given work, how many tasks a plan may have, and that tasks only wait on
earlier tasks are all enforced here, not left to ZIVA's instructions.
"""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

# ZIVA itself plans and coordinates; these are the agents it can hand work to.
AssignableAgent = Literal["nyansa", "ananse", "sika", "dawuro", "okyeame"]
MAX_TASKS = 8


class PlannedTask(BaseModel):
    agent: AssignableAgent = Field(description="The agent that does this task.")
    title: str = Field(min_length=3, max_length=120, description="A short name for the task.")
    brief: str = Field(
        min_length=20,
        max_length=4000,
        description="The written brief the agent receives: what to do, for whom, and any limits.",
    )
    done_when: str = Field(
        min_length=5, max_length=1000, description="What the finished document must contain."
    )
    depends_on: list[int] = Field(
        default_factory=list,
        description="Numbers of earlier tasks (counting from 1) that must finish first.",
    )


class PlanDraft(BaseModel):
    summary: str = Field(
        min_length=10, max_length=2000, description="One paragraph: what will be delivered."
    )
    tasks: list[PlannedTask] = Field(min_length=1, max_length=MAX_TASKS)

    @model_validator(mode="after")
    def tasks_wait_only_on_earlier_tasks(self) -> Self:
        for number, task in enumerate(self.tasks, start=1):
            for earlier in task.depends_on:
                if not 1 <= earlier < number:
                    raise ValueError(f"Task {number} can only wait on tasks 1 to {number - 1}.")
        return self
