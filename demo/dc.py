from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy   # 或 BestFirst...
from crawl4ai.deep_crawling.filters import FilterChain, URLPatternFilter

# 只保留前缀为 https://docs.crawl4ai.com/core/ 的链接
prefix_filter = URLPatternFilter(
    patterns=["https://docs.crawl4ai.com/core/*"]
)

filter_chain = FilterChain([prefix_filter])

async def main():
    config = CrawlerRunConfig(
        deep_crawl_strategy=BFSDeepCrawlStrategy(
            max_depth=3,
            include_external=False,
            filter_chain=filter_chain      # ← 挂上去即可
        ),
        stream=True
    )

    async with AsyncWebCrawler() as crawler:
        async for result in await crawler.arun("https://docs.crawl4ai.com/core/index.html", config=config):
            print(result.url) 
