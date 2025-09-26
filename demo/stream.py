import asyncio
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
from crawl4ai.content_scraping_strategy import LXMLWebScrapingStrategy
from crawl4ai.deep_crawling import DFSDeepCrawlStrategy
from crawl4ai.deep_crawling import BestFirstCrawlingStrategy
from crawl4ai.deep_crawling.scorers import KeywordRelevanceScorer
from crawl4ai.deep_crawling.filters import FilterChain, URLPatternFilter

site="https://istio.io/latest/zh/docs/"

prefix_filter = URLPatternFilter(
    patterns=[f"{site}*"]
)

llm_filter = LLMContentFilter(
        llm_config = LLMConfig(provider="openai/iic/Tongyi-DeepResearch-30B-A3B",api_token="ms-051829f9-88bc-48ac-9e0f-b5e0a595a3c4",baseurl="https://api-inference.modelscope.cn/v1"), #or use environment variable
        instruction="""
        Focus on extracting the core educational content.
        Include:
        - Key concepts and explanations
        - Important code examples
        - Essential technical details
        Exclude:
        - Navigation elements
        - Sidebars
        - Footer content
        Format the output as clean markdown with proper code blocks and headers.
        """,
        chunk_token_threshold=4096,  # Adjust based on your needs
        verbose=True
    )

filter_chain = FilterChain([prefix_filter])


async def main():
    # Basic configuration
    bfsstrategy = BFSDeepCrawlStrategy(
        max_depth=3,               # Crawl initial page + 2 levels deep
        include_external=False,    # Stay within the same domain
        max_pages=100,              # Maximum number of pages to crawl (optional)
        # score_threshold=0.3,       # Minimum score for URLs to be crawled (optional)
        filter_chain=filter_chain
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
        #url_scorer=scorer,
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
            async for result in await crawler.arun(site, config=config):
                # Process each result as it becomes available
                print(f"URL: {result.url}")
                # print(f"Title: {result.cleaned_html}")

if __name__ == "__main__":
    asyncio.run(main())
