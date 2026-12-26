import os
import json

from dotenv import load_dotenv
from langchain_groq import ChatGroq
import requests
from agent.schemas import CompanyExtraction

load_dotenv()


def get_model():
    model_name = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-120b"
    )

    return ChatGroq(
        model=model_name,
        temperature=0,
        max_tokens=2000,
        reasoning_effort="low",
        max_retries=5
    )


def calculate_cost(input_tokens, output_tokens):
    """
    Prices are supplied through .env as USD per million tokens.
    If prices are not configured, cost is returned as None.
    """

    input_price = os.getenv("GROQ_INPUT_PRICE_PER_MILLION")
    output_price = os.getenv("GROQ_OUTPUT_PRICE_PER_MILLION")

    if not input_price or not output_price:
        return None

    input_price = float(input_price)
    output_price = float(output_price)

    cost = (
        (input_tokens / 1_000_000) * input_price
        + (output_tokens / 1_000_000) * output_price
    )

    return round(cost, 8)


def get_token_usage(response):
    usage = getattr(response, "usage_metadata", None) or {}

    input_tokens = usage.get("input_tokens", 0)
    output_tokens = usage.get("output_tokens", 0)

    # Fallback for responses exposing provider-specific usage.
    if not input_tokens and not output_tokens:
        response_metadata = getattr(
            response,
            "response_metadata",
            {}
        ) or {}

        token_usage = response_metadata.get("token_usage", {})

        input_tokens = token_usage.get("prompt_tokens", 0)
        output_tokens = token_usage.get("completion_tokens", 0)

    return {
        "input_tokens": int(input_tokens or 0),
        "output_tokens": int(output_tokens or 0),
        "total_tokens": int(input_tokens or 0) + int(output_tokens or 0)
    }


def calculate_confidence(extraction, website_data, search_data):
    """
    A simple transparent heuristic, not an LLM-generated score.
    It considers completeness and the availability of source URLs.
    """

    score = 0.0

    if extraction.company_overview:
        score += 0.25

    if extraction.target_audience:
        score += 0.20

    if extraction.contact_points:
        score += 0.15

    if extraction.leadership:
        score += 0.20

    if website_data.get("source_urls"):
        score += 0.10

    if search_data or website_data.get("linkedin_links"):
        score += 0.10

    return round(min(score, 1.0), 2)

def find_linkedin(name, company):
    key = os.getenv("TAVILY_API_KEY")
    try:
        r = requests.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": f"{name} {company} LinkedIn",
                  "include_domains": ["linkedin.com"], "max_results": 5},
            timeout=20,
        )
        r.raise_for_status()
        for item in r.json().get("results", []):
            url = item.get("url", "")
            title = item.get("title", "").lower()
            text = title + " " + item.get("content", "").lower()
            if ("linkedin.com/in/" in url and company in text
                    and all(p in title for p in name.lower().split())):
                return url
    except requests.RequestException:
        pass
    return None 

def extract_company_information(
    domain,
    website_data,
    search_data
):
    blocked = ("nubiapage.com", "rayaadvisory.com", "justraisedfunding.com")
    search_data = [
        item for item in search_data
        if not any(b in (item.get("url") or "") for b in blocked)
    ]

    model = get_model()

    website_context = website_data.get(
        "combined_text",
        ""
    )[:8000]

    search_context = json.dumps(
        search_data,
        ensure_ascii=False
    )[:4000]

    email_context = website_data.get("emails", [])
    linkedin_context = website_data.get("linkedin_links", [])

    prompt = f"""
You are a company research and lead enrichment assistant.

Extract accurate company information using ONLY the supplied evidence.

COMPANY DOMAIN:
{domain}

WEBSITE CONTENT:
{website_context}

EMAILS FOUND ON WEBSITE:
{email_context}

LINKEDIN LINKS FOUND ON WEBSITE:
{linkedin_context}

ADDITIONAL SEARCH RESULTS:
{search_context}

INSTRUCTIONS:

1. Write the company overview in exactly two concise sentences.
2. Identify the target audience or ideal customer profile.
3. Include only generic/public company contact emails.
4. Extract founders, co-founders, CEO and other publicly identified
   leadership members.
5. Include LinkedIn URLs only if the evidence clearly connects the
   URL to that person.
6. Do not invent names, job titles, email addresses or URLs.
7. If information is unavailable, return an empty list or null.
8. Include source URLs that support the extracted information.
9. Do not treat search snippets as verified facts if the evidence
   does not clearly establish the connection.

Return the information in valid JSON format matching the
provided Pydantic schema. Do not include any text outside
the JSON object."""
    prompt += (
        "\nReturn ONLY a JSON object matching this JSON schema:\n"
        + json.dumps(CompanyExtraction.model_json_schema())
    )
    prompt += "\nList at most 8 leaders and at most 5 source_urls. Keep it short."
    structured_model = model.with_structured_output(
        CompanyExtraction,
        method="json_mode",
        include_raw=True
    )

    result = structured_model.invoke(prompt)

    raw_response = result.get("raw")
    extraction = result.get("parsed")

    if extraction is None:
        raise ValueError(
            "The LLM did not return valid structured company data."
        )

    token_usage = get_token_usage(raw_response)

    estimated_cost = calculate_cost(
        token_usage["input_tokens"],
        token_usage["output_tokens"]
    )

    confidence = calculate_confidence(
        extraction,
        website_data,
        search_data
    )

    # Keep only source URLs that were actually collected.
    known_sources = set(website_data.get("source_urls", []))

    for item in search_data:
        if item.get("url"):
            known_sources.add(item["url"])

    extracted_sources = [
        url for url in extraction.source_urls
        if url in known_sources
    ]

    # Add source pages as supporting references.
    for url in website_data.get("source_urls", []):
        if url not in extracted_sources:
            extracted_sources.append(url)

    # Keep contact emails grounded in website evidence.
    verified_emails = set(email_context)

    final_contacts = [
        email
        for email in extraction.contact_points
        if email in verified_emails
    ]

    final_data = extraction.model_dump()

    final_data["contact_points"] = final_contacts
    final_data["source_urls"] = extracted_sources

    for person in final_data["leadership"]:
        if "linkedin.com/in/" not in (person.get("linkedin_url") or ""):
            person["linkedin_url"] = None
            
    for person in final_data["leadership"][:8]:
        if not person.get("linkedin_url"):
            person["linkedin_url"] = find_linkedin(
                person["name"], domain.split(".")[0])

    leaders = final_data["leadership"]
    if leaders:
        missing = sum(not p["linkedin_url"] for p in leaders)
        confidence = round(confidence - 0.10 * missing / len(leaders), 2)

    return {
        "extracted_data": final_data,
        "token_usage": token_usage,
        "estimated_cost_usd": estimated_cost,
        "confidence_score": confidence
    }