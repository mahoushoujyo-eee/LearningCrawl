import asyncio
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
from crawl4ai.content_scraping_strategy import LXMLWebScrapingStrategy
from crawl4ai.deep_crawling import DFSDeepCrawlStrategy
from crawl4ai.deep_crawling import BestFirstCrawlingStrategy
from crawl4ai.deep_crawling.scorers import KeywordRelevanceScorer


async def main():
    # Basic configuration
    bfsstrategy = BFSDeepCrawlStrategy(
        max_depth=2,               # Crawl initial page + 2 levels deep
        include_external=False,    # Stay within the same domain
        max_pages=50,              # Maximum number of pages to crawl (optional)
        # score_threshold=0.3,       # Minimum score for URLs to be crawled (optional)
    )

    # Basic configuration
    dfsstrategy = DFSDeepCrawlStrategy(
        max_depth=2,               # Crawl initial page + 2 levels deep
        include_external=False,    # Stay within the same domain
        max_pages=30,              # Maximum number of pages to crawl (optional)
        #score_threshold=0.5,       # Minimum score for URLs to be crawled (optional)
    )

    # Create a scorer
    scorer = KeywordRelevanceScorer(
        keywords=["ai", "chat", "llm", "LLM"],
        weight=0.7
    )

    # Configure the strategy
    strategy = BestFirstCrawlingStrategy(
        max_depth=2,
        include_external=False,
        url_scorer=scorer,
        max_pages=25,              # Maximum number of pages to crawl (optional)
    )

    # Configure a 2-level deep crawl
    config = CrawlerRunConfig(
        deep_crawl_strategy=bfsstrategy,
        scraping_strategy=LXMLWebScrapingStrategy(),
        verbose=True,
        stream=True,
    )

    async with AsyncWebCrawler() as crawler:
            async for result in await crawler.arun("https://docs.spring.io/spring-ai/reference/1.1/index.html", config=config):
                # Process each result as it becomes available
                print(f"URL: {result.url}")
                # print(f"Title: {result.cleaned_html}")

if __name__ == "__main__":
    asyncio.run(main())
