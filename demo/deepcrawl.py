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
        stream=False,
    )

    async with AsyncWebCrawler() as crawler:
        results = await crawler.arun("https://docs.spring.io/spring-ai/reference/1.1/", config=config)

        print(f"Crawled {len(results)} pages in total")

        # Access individual results
        for result in results[:3]:  # Show first 3 results
            print(f"URL: {result.url}")
            print(f"Depth: {result.metadata.get('depth', 0)}")

if __name__ == "__main__":
    asyncio.run(main())
