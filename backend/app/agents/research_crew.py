"""
research_crew.py
Two-agent sequential pipeline using pure LangChain (no crewai package required).

All crewai 0.x versions bundle embedchain/chromadb as mandatory deps, causing
multi-GB installs and timeout failures. This implementation provides identical
functionality using langchain AgentExecutor - same @tool decorator, same ChatGroq
LLM, same sequential Researcher -> Writer flow, zero dependency bloat.

Public API:
    run_market_research(topic: str) -> str
"""

import io
import os
import re
import sys
from datetime import datetime
from pathlib import Path

# Guarantee UTF-8 I/O in every thread on Windows before LangChain is imported.
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

from dotenv import load_dotenv
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_groq import ChatGroq

from app.tools.search_tools import web_search, web_scraper

# Always resolve .env relative to this file (backend/.env) so it loads
# correctly regardless of the directory the process is launched from.
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=_ENV_FILE, override=True)


# ?? Report persistence directory ??????????????????????????????????????????????
REPORTS_DIR = Path(__file__).resolve().parents[2] / "reports"
REPORTS_DIR.mkdir(exist_ok=True)


def _safe_print(text: str) -> None:
    """Print text to stdout, replacing any un-encodable characters to avoid
    charmap errors on Windows (e.g. emoji like \U0001f50d returned by DuckDuckGo)."""
    try:
        print(text)
    except UnicodeEncodeError:
        safe = text.encode(sys.stdout.encoding or "utf-8", errors="replace").decode(
            sys.stdout.encoding or "utf-8", errors="replace"
        )
        print(safe)


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "_", text)
    return text[:60]


def _persist_report(topic: str, report: str) -> Path:
    if not report or not report.strip():
        raise ValueError(
            "Writer agent returned an empty report. "
            "This usually means the LLM hit a content filter or a context limit. "
            "Try a more specific topic or a different model."
        )
    stamp    = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{stamp}_{_slugify(topic)}.md"
    path     = REPORTS_DIR / filename
    path.write_text(report, encoding="utf-8")
    _safe_print(f"\nReport saved: {path}\n")
    return path


def _build_llm(temperature: float = 0.2) -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "GROQ_API_KEY is not set. Add it to backend/.env and restart."
        )
    return ChatGroq(
        model_name=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=temperature,
        groq_api_key=api_key,
    )


# ?? Agent 1: Lead Researcher ??????????????????????????????????????????????????

def _run_researcher(topic: str, llm: ChatGroq) -> str:
    """
    Senior Market Research Specialist.
    Uses WebSearchTool + WebScraperTool to harvest raw intelligence.
    """
    system_prompt = (
        "You are a Senior Market Research Specialist with 15 years of experience "
        "across technology, finance, healthcare, and energy sectors. "
        "You have a PhD in Applied Economics. You are ruthlessly fact-focused - "
        "you never speculate without data, and you always cite source URLs. "
        "\n\nYour task: Research the given market topic thoroughly by:\n"
        "1. Running multiple focused web searches with varied queries "
        "(market size, CAGR, key players, recent news, regulation, trends).\n"
        "2. Scraping at least 3-4 of the most relevant pages for detailed content.\n"
        "3. Extracting and organising: market size & CAGR, 5+ major trends with "
        "supporting figures, key companies with market position insights, significant "
        "news from the last 12-18 months, regulatory/technology risks, and emerging "
        "opportunities.\n"
        "4. Including every source URL inline with the relevant facts.\n\n"
        "Return a detailed structured intelligence briefing as bullet points, "
        "grouped by category. Minimum 600 words."
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "Research this topic in depth: {input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    agent    = create_openai_tools_agent(llm, [web_search, web_scraper], prompt)
    executor = AgentExecutor(
        agent=agent,
        tools=[web_search, web_scraper],
        verbose=False,
        callbacks=[],        # suppress LangChain stdout callbacks (charmap-safe)
        max_iterations=8,
        handle_parsing_errors=True,
    )

    result = executor.invoke({"input": topic})
    return result.get("output", "")


# ?? Agent 2: Executive Writer ?????????????????????????????????????????????????

def _run_writer(topic: str, research_notes: str, llm: ChatGroq) -> str:
    """
    Expert Business Intelligence Writer.
    No web tools - works purely from the researcher's notes.
    """
    today = datetime.now().strftime("%B %d, %Y")

    system_prompt = (
        "You are an Expert Business Intelligence Writer and former McKinsey & Company "
        "Senior Partner. You have written hundreds of board-level strategy documents "
        "and market entry reports. You produce crystal-clear executive narratives with "
        "zero filler. Every sentence adds value.\n\n"
        f"Today's date: {today}\n\n"
        "Using ONLY the research notes provided, write a complete executive market "
        "intelligence report in this exact markdown structure:\n\n"
        f"# Executive Market Intelligence Report: {topic}\n"
        f"> *Prepared by Market Intelligence Agent | {today}*\n\n"
        "---\n\n"
        "## Executive Summary\n"
        "[3-4 paragraphs. Lead with the single most important insight. Cover overall "
        "market trajectory, top trend, and one strategic recommendation.]\n\n"
        "---\n\n"
        "## Market Overview & Key Statistics\n"
        "[Markdown table: Metric | Value | Source. Include market size, CAGR, "
        "top geography, and 2-3 headline figures.]\n\n"
        "---\n\n"
        "## Major Industry Trends\n"
        "[Number each trend 1-5+. Bold heading + 2-3 sentences + supporting statistic.]\n\n"
        "---\n\n"
        "## Competitive Landscape\n"
        "[Key players, strategic positions, notable moves, market share data.]\n\n"
        "---\n\n"
        "## Risks & Challenges\n"
        "[Regulatory, technology, macroeconomic, competitive risks as labelled bullets.]\n\n"
        "---\n\n"
        "## Future Outlook & Strategic Opportunities\n"
        "[12-month, 3-year, 5-year horizon analysis. Identify 2-3 strategic opportunities.]\n\n"
        "---\n\n"
        "## Sources & References\n"
        "[Numbered list of all URLs cited.]\n\n"
        "---\n\n"
        "Rules: Third-person executive tone. Bold all key terms and figures. "
        "Minimum 900 words. Do NOT invent facts not in the research notes."
    )

    # Writer uses a direct LLM chain - no tools needed, AgentExecutor with
    # zero tools calls llm.bind_tools([]) which is undefined behaviour.
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "Research notes to transform into the executive report:\n\n{input}"),
    ])

    chain = prompt | llm | StrOutputParser()

    print("\nAgent 2 - Executive Writer is drafting the report...\n")
    return chain.invoke({"input": research_notes})


# ?? Public entry point ????????????????????????????????????????????????????????

def run_market_research(topic: str) -> tuple[str, Path]:
    """
    Run the sequential two-agent pipeline:
      1. Lead Researcher  -> harvests facts, stats, trends from the web
      2. Executive Writer -> structures findings into a 7-section markdown report

    The finished report is saved to backend/reports/ and returned as a tuple.

    Args:
        topic: Any market, industry, or research topic.

    Returns:
        tuple[str, Path]: (full markdown report text, absolute path to saved .md file)

    Raises:
        EnvironmentError: If GROQ_API_KEY is not set.
        RuntimeError: If the researcher returns empty notes.
        ValueError: If the writer returns an empty report.
    """
    _safe_print(f"\nLaunching research crew for: '{topic}'\n")
    llm = _build_llm()

    # Step 1: Researcher harvests raw intelligence
    research_notes = _run_researcher(topic, llm)

    if not research_notes or not research_notes.strip():
        raise RuntimeError(
            "Lead Researcher agent returned empty output. "
            "DuckDuckGo may be rate-limiting requests - wait 60 seconds and retry, "
            "or try a more specific topic."
        )

    # Step 2: Writer structures notes into executive report
    final_report = _run_writer(topic, research_notes, llm)

    # Step 3: Persist to disk (raises ValueError if report is empty)
    saved_path = _persist_report(topic, final_report)

    return final_report, saved_path
