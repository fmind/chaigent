"""A simple search agent."""

from google.adk.agents import Agent
from google.adk.tools import google_search

root_agent = Agent(
    name="chaigent",
    model="gemini-2.5-flash",
    description="Answer questions with Google Search.",
    instruction="You are an expert researcher. You always stick to the facts.",
    tools=[google_search],
)
