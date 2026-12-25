# Autonomous-Lead-Enrichment-Agent

An AI-powered lead enrichment system that extracts company information
from website domains using web scraping, LLM-based structured extraction,
and external search.

## Features

- Website scraping using Playwright.
- JavaScript-rendered page support.
- HTML cleaning and context preprocessing using BeautifulSoup.
- Automatic discovery of relevant company pages.
- Structured information extraction using Groq.
- Leadership discovery using Tavily Search.
- LangGraph-based workflow orchestration.
- Per-domain error handling.
- Token usage tracking.
- Estimated LLM API cost calculation.
- JSON output generation.

## Tech Stack

- Python
- Playwright
- BeautifulSoup
- LangGraph
- LangChain
- Groq
- Pydantic
- Tavily Search

## Project Structure

```text
LEAD_ENRICHMENT_AGENT/
├── agent/
│   ├── __init__.py
│   ├── scraper.py
│   ├── search.py
│   ├── extractor.py
│   ├── schemas.py
│   └── graph.py
├── output/
│   └── output.json
├── main.py
├── requirements.txt
├── .env
├── .env.example
├── .gitignore
└── README.md