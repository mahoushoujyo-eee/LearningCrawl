from crawl4ai import AsyncWebCrawler, AdaptiveCrawler
from crawl4ai import AdaptiveConfig


async def main():
    async with AsyncWebCrawler() as crawler:
        # Create an adaptive crawler (config is optional)
        config = AdaptiveConfig(
            confidence_threshold=0.8,    # Stop when 80% confident (default: 0.7)
            max_pages=30,               # Maximum pages to crawl (default: 20)
            top_k_links=5,              # Links to follow per page (default: 3)
            min_gain_threshold=0.05     # Minimum expected gain to continue (default: 0.1)
        )

        embeddingconfig = AdaptiveConfig(
            strategy="embedding",
            embedding_model="Qwen/Qwen3-Embedding-8B-GGUF",
            embedding_llm_config={
                'provider': 'Qwen/Qwen3-Embedding-8B-GGUF',
                'api_token': 'ms-666',
                'base_url': 'https://ms-ens-757c93d3-2137.api-inference.modelscope.cn/v1'
            }
        )

        adaptive = AdaptiveCrawler(crawler, embeddingconfig)

        # Start crawling with a query
        result = await adaptive.digest(
            start_url="https://docs.python.org/3/",
            query="async context managers"
        )

        # View statistics
        adaptive.print_stats()

        # Get the most relevant content
        relevant_pages = adaptive.get_relevant_content(top_k=5)
        for page in relevant_pages:
            print(f"- {page['url']} (score: {page['score']:.2f})")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())