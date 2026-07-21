from crewai import Task

class ResearchTask:
    @staticmethod
    def create_research_task(agent, query):
        return Task(
            description=f"Search for and analyze the top 5 academic papers related to the query: '{query}'. Extract the title, authors, year, and a brief summary of the findings for each paper.",
            expected_output="A detailed report summarizing the top 5 academic papers, including their titles, authors, years, and key findings.",
            agent=agent
        )