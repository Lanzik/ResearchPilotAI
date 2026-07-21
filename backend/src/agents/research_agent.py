from crewai import Agent, LLM, Task, Crew, Process
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler()
    ]
)

class ResearchAgent:
    @staticmethod
    def create_research_agent(tools=None):
        logging.info("initializing research agent...")
        return Agent(
            role='Senior Research Analyst',
            goal='Discover, analyze, and summarize the latest academic research on a given topic.',
            backstory="""You are an expert research analyst with a deep understanding of academic literature. 
            You are skilled at navigating complex research databases, identifying seminal papers, 
            and extracting key insights that drive innovation.""",
            tools=tools,
            llm=LLM(model="ollama/gemma2:2b", base_url="http://127.0.0.1:11434"),
            verbose=True,
            allow_delegation=False
        )
    
