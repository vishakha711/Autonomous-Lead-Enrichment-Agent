import json
import os
from pathlib import Path

from dotenv import load_dotenv

from agent.graph import agent_graph

load_dotenv()


DOMAINS = [
    "postman.com",
    "supabase.com",
    "vapi.ai"
]


def process_domain(domain):
    print("\n" + "=" * 60)
    print(f"Starting enrichment: {domain}")
    print("=" * 60)

    try:
        result = agent_graph.invoke({
            "domain": domain,
            "search_data": [],
            "search_count": 0,
            "status": "started",
            "error": None
        })

        return result.get("final_result", {
            "domain": domain,
            "status": "failed",
            "error": "No final result returned"
        })

    except Exception as exc:
        print(f"Unexpected error for {domain}: {exc}")

        return {
            "domain": domain,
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
            "tavily_searches": 0,
            "error": str(exc)
        }


def main():
    Path("output").mkdir(exist_ok=True)

    all_results = []

    for domain in DOMAINS:
        result = process_domain(domain)

        all_results.append(result)

        print(f"\nCompleted: {domain}")
        print(f"Status: {result.get('status')}")
        print(f"Tokens: {result.get('token_usage')}")

    output_path = Path("output/output.json")

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            all_results,
            file,
            indent=4,
            ensure_ascii=False
        )

    successful = sum(
        1 for result in all_results
        if result.get("status") == "success"
    )

    total_tokens = sum(
        result.get("token_usage", {}).get("total_tokens", 0)
        for result in all_results
    )

    known_costs = [
        result["estimated_cost_usd"]
        for result in all_results
        if result.get("estimated_cost_usd") is not None
    ]

    print("\n" + "=" * 60)
    print("BATCH PROCESSING COMPLETED")
    print("=" * 60)

    print(f"Total domains: {len(DOMAINS)}")
    print(f"Successful: {successful}")
    print(f"Failed: {len(DOMAINS) - successful}")
    print(f"Total LLM tokens: {total_tokens}")

    if len(known_costs) == len(DOMAINS):
        print(f"Total estimated Groq cost: ${sum(known_costs):.8f}")
    else:
        print("Total estimated Groq cost: Incomplete pricing data")

    print(f"\nResults saved to: {output_path}")


if __name__ == "__main__":
    main()