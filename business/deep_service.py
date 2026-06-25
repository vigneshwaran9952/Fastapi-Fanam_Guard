"""
Deep Research Module
Performs live web searches and provides detailed responses with source URLs.
Now includes Shariat-specific formatting for CBB compliance.
FastAPI-Compatible Version (Fully Non-Blocking)
"""

import asyncio
import httpx
import re
import time
from bs4 import BeautifulSoup
from serpapi.google_search import GoogleSearch
from deep_translator import GoogleTranslator
from random import uniform


class DeepResearchAgent:
    def __init__(self, serpapi_key):
        self.serpapi_key = serpapi_key

    # =========================================================
    # SAFE LLM INVOKE 
    # =========================================================
    def safe_llm_invoke(self, llm, prompt_text, retries=3):
        for attempt in range(retries):
            try:
                result = llm.invoke(prompt_text)
                if result and hasattr(result, "content") and result.content.strip():
                    return result.content
            except Exception:
                if attempt < retries - 1:
                    time.sleep(uniform(1.0, 2.5))
        return "Unable to generate a response."

    # =========================================================
    # URL EXTRACT
    # =========================================================
    def extract_urls(self, text: str) -> list:
        pattern = re.compile(r"http[s]?://[^\s'\"]+")
        return list(set(pattern.findall(text)))

    # =========================================================
    # GOOGLE SEARCH (Synchronous)
    # =========================================================
    def search_google(self, query: str) -> list:
        if not self.serpapi_key:
            print("Deep Research Mode Failed: SERPAPI_KEY is missing.")
            return []

        try:
            search = GoogleSearch({
                "q": query,
                "api_key": self.serpapi_key,
                "num": 5
            })
            results = search.get_dict()
            urls = [r["link"] for r in results.get("organic_results", [])[:5]]
            return urls
        except Exception as e:
            print(f"Deep Research Search Error: {e}")
            return []

    # =========================================================
    # SCRAPE (Asynchronous)
    # =========================================================
    async def scrape_urls(self, urls: list) -> str:
        headers = {"User-Agent": "Mozilla/5.0"}
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            tasks = [self._fetch_and_parse(client, url, headers) for url in urls]
            results = await asyncio.gather(*tasks)
            text_dump = "\n\n".join([r for r in results if r])
        return text_dump

    async def _fetch_and_parse(self, client, url, headers):
        try:
            r = await client.get(url, headers=headers)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                for tag in soup(["script", "style", "nav", "footer", "iframe"]):
                    tag.decompose()
                text = soup.get_text(" ", strip=True)
                if len(text) > 500:
                    return f"\n--- SOURCE: {url} ---\n{text[:20000]}"
        except Exception as e:
            print(f"Error fetching {url}: {e}")
        return ""

    # =========================================================
    # TRANSLATION (Synchronous)
    # =========================================================
    def translate_large_text(self, text, target_lang):
        try:
            translator = GoogleTranslator(source="en", target=target_lang)
            chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
            translated_chunks = [translator.translate(chunk) for chunk in chunks]
            return "\n".join(translated_chunks)
        except Exception as e:
            print(f"Translation chunk error: {e}")
            return text

    # =========================================================
    # QUESTION REFRAME (Async via thread wrapper)
    # =========================================================
    async def reframe_question(self, llm, country: str, sector: str, question: str) -> str:
        prompt = f"""You need to create a focused search query for finding current, authoritative information.
Original question: "{question}"
Context: Looking for {country} {sector} sector information
Create a concise search query (3-8 words) that will find the most relevant, current compliance information.
Just return the search query, nothing else."""
        
        # ✅ Wrapped in to_thread to prevent blocking the async loop
        return await asyncio.to_thread(self.safe_llm_invoke, llm, prompt)

    # =========================================================
    # FULL SUMMARIZE METHOD 
    # =========================================================
    async def summarize(
        self,
        llm,
        raw_text_chunks: list,
        country: str,
        sector: str,
        urls: list,
        mode: str = "deep",
        stm_context: list = None
    ):

        url_list = "\n".join([f"{i+1}. {url}" for i, url in enumerate(urls[:5])])
        combined_summaries = "\n---\n".join(raw_text_chunks)
        history_snippet = str(stm_context[-2:]) if stm_context else "No previous history."

        if mode == "shariat":
            prompt = f"""
You are an AI-powered Compliance Assistant for the Central Bank of Bahrain (CBB).

### Researched Information:
{combined_summaries}

### History Snapshot:
{history_snippet}

### User Query:
{country} {sector} compliance question.

Provide:
1. Regulatory Overview
2. Core Shariat Governance Requirements
3. Institutional Responsibilities
4. Operational Implementation
5. Compliance Risks
6. Practical Example
7. Key Takeaways

Sources:
{url_list}
"""
        elif mode == "rag":
            prompt = f"""
Professional compliance answer for {country} {sector}.

Research:
{combined_summaries}

Sources:
{url_list}
"""
        elif mode == "enhance":
            prompt = f"""
Explain in 30+ lines about {country} {sector}.

Research:
{combined_summaries}

Sources:
{url_list}
"""
        else:
            prompt = f"""
Deep research summary for {country} {sector}.

Research:
{combined_summaries}

Sources:
{url_list}
"""
        # ✅ Wrapped in to_thread
        return await asyncio.to_thread(self.safe_llm_invoke, llm, prompt)

    # =========================================================
    # MAIN PROCESS PIPELINE
    # =========================================================
    async def process(
        self,
        llm,
        country: str,
        sector: str,
        question: str,
        language: str,
        lang_code: str,
        stm_context: list,
        mode: str = "deep"
    ):

        reframed = await self.reframe_question(llm, country, sector, question)

        # ✅ Wrapped search_google in to_thread to prevent blocking
        urls = await asyncio.to_thread(self.search_google, reframed)
        if not urls:
            return [], "No relevant sources found.", ""

        scraped_text = await self.scrape_urls(urls)
        if not scraped_text:
            return urls, "Sources found but extraction failed.", ""

        chunks = [scraped_text[i:i+20000] for i in range(0, len(scraped_text), 20000)]

        english_summary = await self.summarize(
            llm, chunks, country, sector, urls, mode, stm_context
        )

        final_answer = english_summary

        if lang_code and lang_code != "en" and language.lower() != "english":
            # ✅ Wrapped translation in to_thread to prevent blocking
            final_answer = await asyncio.to_thread(self.translate_large_text, english_summary, lang_code)

        return urls, final_answer, english_summary