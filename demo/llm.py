import asyncio
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, LLMConfig, DefaultMarkdownGenerator
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
from crawl4ai.content_scraping_strategy import LXMLWebScrapingStrategy
from crawl4ai.deep_crawling import DFSDeepCrawlStrategy
from crawl4ai.deep_crawling import BestFirstCrawlingStrategy
from crawl4ai.deep_crawling.scorers import KeywordRelevanceScorer
from crawl4ai.deep_crawling.filters import FilterChain, URLPatternFilter
from crawl4ai.content_filter_strategy import LLMContentFilter, PruningContentFilter

site="https://istio.io/latest/zh/docs/"

prefix_filter = URLPatternFilter(
    patterns=[f"{site}*"]
)

llm_filter = LLMContentFilter(
        llm_config = LLMConfig(provider="openai/deepseek-v3-0324",api_token="sk-666",base_url="https://api.qnaigc.com/v1"), #or use environment variable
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

common_filter = PruningContentFilter(
                threshold=0.4,
                threshold_type="fixed"
            )

filter_chain = FilterChain([prefix_filter])

md_generator = DefaultMarkdownGenerator(
        content_filter=common_filter,
        options={"ignore_links": True,"ignore_images": True}
    )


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
        markdown_generator=md_generator,
    )

    async with AsyncWebCrawler() as crawler:
            async for result in await crawler.arun(site, config=config):
                # Process each result as it becomes available
                print(f"URL: {result.url}")
                # print(result.markdown.fit_markdown) 

if __name__ == "__main__":
    asyncio.run(main())
