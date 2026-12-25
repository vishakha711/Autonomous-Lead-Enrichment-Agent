from langgraph.graph import StateGraph, START, END

from agent.schemas import AgentState
from agent.scraper import scrape_website
from agent.search import search_leadership
from agent.extractor import extract_company_information


def scrape_node(state: AgentState):
    domain = state["domain"]

    print(f"\n[SCRAPER] Processing {domain}")

    try:
        website_data = scrape_website(domain)

        return {
            "website_data": website_data,
            "status": "scraped",
            "error": None
        }

    except Exception as exc:
        return {
            "website_data": {},
            "status": "failed",
            "error": str(exc)
        }


def should_search(state: AgentState):
    if state.get("status") == "failed":
        return "finish"

    website_data = state.get("website_data", {})

    has_leadership = bool(
        website_data.get("linkedin_links")
    )

    # Search if no leadership-related evidence was found.
    if not has_leadership:
        return "search"

    return "extract"


def search_node(state: AgentState):
    domain = state["domain"]

    print(f"[TAVILY] Searching leadership information for {domain}")

    results = search_leadership(domain)

    return {
        "search_data": results,
        "search_count": 1
    }


def extract_node(state: AgentState):
    domain = state["domain"]

    print(f"[EXTRACTOR] Extracting company information for {domain}")

    try:
        result = extract_company_information(
            domain=domain,
            website_data=state.get("website_data", {}),
            search_data=state.get("search_data", [])
        )

        return {
            "extracted_data": result["extracted_data"],
            "token_usage": result["token_usage"],
            "estimated_cost_usd": result["estimated_cost_usd"],
            "confidence_score": result["confidence_score"],
            "status": "success",
            "error": None
        }

    except Exception as exc:
        return {
            "status": "failed",
            "error": f"Extraction failed: {str(exc)}"
        }


def finish_node(state: AgentState):
    if state.get("status") == "failed":
        return {
            "final_result": {
                "domain": state["domain"],
                "status": "failed",
                "company_overview": None,
                "target_audience": [],
                "contact_points": [],
                "leadership": [],
                "confidence_score": 0.0,
                "source_urls": [],
                "token_usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0
                },
                "estimated_cost_usd": None,
                "tavily_searches": state.get("search_count", 0),
                "error": state.get("error")
            }
        }

    extracted = state.get("extracted_data", {})

    return {
        "final_result": {
            "domain": state["domain"],
            "status": state.get("status", "failed"),
            "company_overview": extracted.get("company_overview"),
            "target_audience": extracted.get("target_audience", []),
            "contact_points": extracted.get("contact_points", []),
            "leadership": extracted.get("leadership", []),
            "confidence_score": state.get("confidence_score", 0.0),
            "source_urls": extracted.get("source_urls", []),
            "token_usage": state.get("token_usage", {
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0
            }),
            "estimated_cost_usd": state.get("estimated_cost_usd"),
            "tavily_searches": state.get("search_count", 0),
            "error": state.get("error")
        }
    }


def build_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("scrape", scrape_node)
    workflow.add_node("search", search_node)
    workflow.add_node("extract", extract_node)
    workflow.add_node("finish", finish_node)

    workflow.add_edge(START, "scrape")

    workflow.add_conditional_edges(
        "scrape",
        should_search,
        {
            "search": "search",
            "extract": "extract",
            "finish": "finish"
        }
    )

    workflow.add_edge("search", "extract")
    workflow.add_edge("extract", "finish")
    workflow.add_edge("finish", END)

    return workflow.compile()


agent_graph = build_graph()