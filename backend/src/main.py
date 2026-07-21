import os
from dotenv import load_dotenv
from crewai import Crew, Process
from agents.research_agent import ResearchAgent
from tasks.research_task import ResearchTask
from tools.semantic_scholar_tool import SemanticScholarTool
import logging

# Load environment variables
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler()
    ]
)

def run_research_crew(query: str):
    """
    Orchestrates the ResearchPilotAI Crew to perform research,
    synthesize findings, and write a styled report.
    """
    print(f"Starting ResearchPilotAI Crew for query: '{query}'")
    
    # Initialize custom tools
    semantic_scholar_tool = SemanticScholarTool()
    
    # Initialize agents
    research_agent = ResearchAgent.create_research_agent(tools=[semantic_scholar_tool])
    
    # Define tasks
    research_task = ResearchTask.create_research_task(agent=research_agent, query=query)
    
    # Crew setup
    crew = Crew(
        agents=[research_agent],
        tasks=[research_task],
        process=Process.sequential,
        verbose=True
    )
    
    return crew.kickoff()

if __name__ == "__main__":
    # Simple test run
    # test_query = "Autonomous multi-agent systems in academic research"
    ###################
    # 1. Instantiate the agent
    agent = ResearchAgent.create_research_agent()

    # 2. Define a simple test task
    test_task = Task(
        description="Provide a brief 3-bullet summary of what heat energy is and why it matters.",
        expected_output="A concise summary with 3 bullet points.",
        agent=agent
    )

    # 3. Assemble a single-agent crew
    crew = Crew(
        agents=[agent],
        tasks=[test_task],
        process=Process.sequential,
        verbose=True
    )

    # 4. Kick off the execution
    logging.info("Starting test execution...")
    result = crew.kickoff()

    print("\n" + "="*50)
    print("FINAL OUTPUT:")
    print("="*50)
    print(result)
    ########################
    # result = run_research_crew(test_query)
    # print("\n\n--- FINAL RESULT ---\n")
    # print(result)