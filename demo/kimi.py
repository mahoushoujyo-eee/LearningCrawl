#!/usr/bin/env python3
"""
递归爬取指定 URL 前缀下的所有页面，并保存为 Markdown。
用法：
    python crawl_site.py https://docs.project.com/v1.0/ ./docs_md
"""
import asyncio
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import aiofiles
from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler
from tqdm.asyncio import tqdm  # 进度条

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; Crawl4aiDocBot/1.0; +https://yourdomain/bot)"
}
MAX_DEPTH = 10                 # 最大递归深度
CONCURRENCY = 10               # 并发协程数
LINK_FILTER_RE = None          # 可额外传入正则，过滤掉不想抓的链接


class RecursiveMarkdownCrawler:
    def __init__(self, start_url: str, output_dir: Path,
                 max_depth: int = MAX_DEPTH, concurrency: int = CONCURRENCY):
        self.start_url = start_url.rstrip("/") + "/"
        self.domain = urlparse(start_url).netloc
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.max_depth = max_depth
        self.seen = set()               # 已抓过的 URL
        self.queue = asyncio.Queue()    # (url, depth)
        self.sem = asyncio.Semaphore(concurrency)

    # ---------- 工具 ----------
    def normalize(self, url: str) -> str:
        """去掉 hash，去掉末尾 /，方便去重。"""
        return url.split("#")[0].rstrip("/")

    def is_internal(self, url: str) -> bool:
        """只抓同域且以 start_url 为前缀的链接。"""
        return url.startswith(self.start_url) and urlparse(url).netloc == self.domain

    def md_filename(self, url: str) -> Path:
        """把 URL 映射成文件路径，保持目录层级。"""
        rel = url.replace(self.start_url, "").strip("/")
        if not rel or rel.endswith("/"):
            rel += "index"
        rel += ".md"
        # 防止非法文件名
        rel = re.sub(r'[<>:\"|?*]', "_", rel)
        return self.output_dir / rel

    # ---------- 爬取 + 解析 ----------
    async def fetch_one(self, crawler: AsyncWebCrawler, url: str) -> str | None:
        """返回 markdown 字符串，失败返回 None。"""
        async with self.sem:
            try:
                result = await crawler.arun(
                    url=url,
                    headers=HEADERS,
                    # 只取正文区域，提高 Markdown 质量
                    css_selector="main, article, .content, #content, .doc, .documentation",
                    exclude_external_links=True,
                    process_iframe=True,
                    remove_overlay_elements=True,
                )
                if result.success:
                    return result.markdown
            except Exception as e:
                print(f"[WARN] 抓取失败 {url} : {e}")
            return None

    async def save_md(self, url: str, md: str):
        file_path = self.md_filename(url)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(file_path, "w", encoding="utf-8") as f:
            await f.write(f"<!-- Source: {url} -->\n\n{md}")
        print(f"[SAVE] {file_path}  ({len(md)} chars)")

    # ---------- 链接发现 ----------
    def extract_links(self, html: str, current_url: str) -> list[str]:
        soup = BeautifulSoup(html, "lxml")
        links = []
        for a in soup.select("a[href]"):
            href = a["href"].strip()
            if href.startswith("mailto:") or href.startswith("javascript:"):
                continue
            full = urljoin(current_url, href)
            if self.is_internal(full):
                if LINK_FILTER_RE and not LINK_FILTER_RE.search(full):
                    continue
                links.append(self.normalize(full))
        return links

    # ---------- 主循环 ----------
    async def worker(self, crawler: AsyncWebCrawler):
        while True:
            url, depth = await self.queue.get()
            if url in self.seen or depth > self.max_depth:
                self.queue.task_done()
                continue
            self.seen.add(url)

            md = await self.fetch_one(crawler, url)
            if md is None:          # 抓取失败，跳过解析
                self.queue.task_done()
                continue

            await self.save_md(url, md)

            # 发现新链接并入队
            # 这里复用 crawl4ai 返回的 html，也可以自己再请求一次
            links = self.extract_links(md, url)   # 用 markdown 里的 html 片段可能不全
            # 更保险：再请求一次 raw html
            raw_result = await crawler.arun(url=url, headers=HEADERS, css_selector=None)
            if raw_result.success:
                links = self.extract_links(raw_result.html, url)

            for link in links:
                if link not in self.seen:
                    self.queue.put_nowait((link, depth + 1))

            self.queue.task_done()

    async def run(self):
        self.queue.put_nowait((self.normalize(self.start_url), 0))
        async with AsyncWebCrawler(headless=False) as crawler:
            workers = [
                asyncio.create_task(self.worker(crawler))
                for _ in range(CONCURRENCY)
            ]
            await self.queue.join()
            # 全部完成后取消 worker
            for w in workers:
                w.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        print(f"[DONE] 共抓取 {len(self.seen)} 页，保存在 {self.output_dir}")


# ---------- CLI ----------
if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python crawl_site.py <start_url> <output_dir>")
        sys.exit(1)
    start_url, out = sys.argv[1], Path(sys.argv[2])
    crawler = RecursiveMarkdownCrawler(start_url, out)
    asyncio.run(crawler.run())