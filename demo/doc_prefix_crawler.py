#!/usr/bin/env python3
"""
文档前缀爬虫 - 使用 crawl4ai 爬取指定URL前缀下的所有内容
支持自动发现页面、并发爬取、Markdown输出等功能
"""

import asyncio
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse, parse_qs
from urllib.robotparser import RobotFileParser

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from crawl4ai.content_filter_strategy import PruningContentFilter


def parse_url_to_base_and_prefix(full_url: str) -> tuple[str, str]:
    """
    从完整URL中解析出基础URL和路径前缀
    
    Args:
        full_url: 完整的URL，如 "https://docs.spring.io/spring-ai/reference/1.1/api/chatclient.html"
    
    Returns:
        tuple: (base_url, url_prefix)
        例如: ("https://docs.spring.io", "spring-ai/reference/1.1")
    """
    parsed = urlparse(full_url)
    
    # 构建基础URL (协议 + 域名)
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    
    # 处理路径，移除开头的斜杠
    path = parsed.path.strip('/')
    
    if not path:
        return base_url, ""
    
    # 分割路径
    path_parts = path.split('/')
    
    # 移除最后一个部分（通常是文件名）
    if path_parts and ('.' in path_parts[-1] or path_parts[-1] in ['index', 'home']):
        path_parts = path_parts[:-1]
    
    # 对于文档网站，通常需要保留到版本号层级，而不是具体的子目录
    # 检查是否有版本号模式（如 1.1, v1.0, 2.3.4 等）
    version_pattern = r'^(v?\d+(\.\d+)*(-\w+)?)$'
    
    # 找到版本号的位置
    version_index = -1
    for i, part in enumerate(path_parts):
        if re.match(version_pattern, part):
            version_index = i
            break
    
    # 如果找到版本号，保留到版本号这一层
    if version_index >= 0:
        path_parts = path_parts[:version_index + 1]
    else:
        # 如果没有版本号，检查最后一个部分是否是文件（有扩展名）
        # 只有当最后一个部分是文件时才移除，否则保留完整路径
        if path_parts and '.' in path_parts[-1]:
            path_parts = path_parts[:-1]
        # 对于目录路径（如 /zh/docs/hertz/），保留完整路径
    
    # 重新组合路径作为前缀
    url_prefix = '/'.join(path_parts) if path_parts else ""
    
    return base_url, url_prefix


class DocumentationPrefixCrawler:
    """文档前缀爬虫类 - 爬取指定URL前缀下的所有页面"""
    
    def __init__(self, base_url: str, url_prefix: str, output_dir: str = "crawled_docs"):
        """
        初始化爬虫
        
        Args:
            base_url: 基础URL (如 https://docs.example.com)
            url_prefix: URL前缀 (如 /api/v1/ 或 /docs/guide/)
            output_dir: 输出目录
        """
        self.base_url = base_url.rstrip('/')
        self.url_prefix = url_prefix.strip('/')
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 存储发现的URL和失败的URL
        self.discovered_urls: Set[str] = set()
        self.failed_urls: List[str] = []
        self.crawled_urls: Set[str] = set()
        
        # 配置爬虫 - 增加超时时间和重试机制
        self.browser_config = BrowserConfig(
            headless=True,
            verbose=False,
        )
        
        # 配置Markdown生成器和内容过滤器
        self.markdown_generator = DefaultMarkdownGenerator(
            content_filter=PruningContentFilter(
                threshold=0.4,
                threshold_type="fixed"
            ),
            options={
                "ignore_links": False,
                "body_width": 120,
                "ignore_images": False
            }
        )
        
        self.crawler_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            markdown_generator=self.markdown_generator,
            wait_for_images=False,  # 关闭等待图片加载以提高速度
            screenshot=False,
            pdf=False,
            page_timeout=120000,  # 页面超时120秒
            delay_before_return_html=2.0,  # 等待2秒让页面完全加载
        )
    
    async def discover_urls_from_sitemap(self) -> List[str]:
        """从sitemap发现URL"""
        sitemap_urls = [
            f"{self.base_url}/sitemap.xml",
            f"{self.base_url}/sitemap_index.xml",
            f"{self.base_url}/robots.txt"
        ]
        
        discovered = []
        
        async with AsyncWebCrawler(config=self.browser_config) as crawler:
            for sitemap_url in sitemap_urls:
                try:
                    result = await crawler.arun(sitemap_url, config=self.crawler_config)
                    if result.success and result.html:
                        # 解析sitemap中的URL
                        urls = self._extract_urls_from_sitemap(result.html)
                        discovered.extend(urls)
                        print(f"✅ 从 {sitemap_url} 发现 {len(urls)} 个URL")
                except Exception as e:
                    print(f"⚠️  无法访问 {sitemap_url}: {e}")
        
        return discovered
    
    def _extract_urls_from_sitemap(self, content: str) -> List[str]:
        """从sitemap内容中提取URL"""
        urls = []
        
        # XML sitemap格式
        url_pattern = r'<loc>(.*?)</loc>'
        xml_urls = re.findall(url_pattern, content, re.IGNORECASE)
        urls.extend(xml_urls)
        
        # robots.txt格式
        if 'sitemap:' in content.lower():
            sitemap_pattern = r'sitemap:\s*(https?://[^\s]+)'
            sitemap_urls = re.findall(sitemap_pattern, content, re.IGNORECASE)
            for sitemap_url in sitemap_urls:
                # 递归获取sitemap中的URL
                try:
                    # 这里简化处理，实际应该递归爬取
                    pass
                except:
                    pass
        
        return urls
    
    async def discover_urls_by_crawling(self, start_urls: List[str] = None, max_depth: int = 3) -> List[str]:
        """通过爬取页面发现URL"""
        if not start_urls:
            start_urls = [f"{self.base_url}/{self.url_prefix}"]
        
        discovered = set()
        to_crawl = set(start_urls)
        crawled = set()
        current_depth = 0
        
        async with AsyncWebCrawler(config=self.browser_config) as crawler:
            while to_crawl and current_depth < max_depth:
                current_level = list(to_crawl)
                to_crawl.clear()
                
                print(f"🔍 第 {current_depth + 1} 层爬取，处理 {len(current_level)} 个URL")
                
                for url in current_level:
                    if url in crawled:
                        continue
                    
                    try:
                        result = await crawler.arun(url, config=self.crawler_config)
                        if result.success and result.html:
                            # 提取页面中的链接
                            page_links = self._extract_links_from_html(result.html, url)
                            if page_links:
                                print(f"  📋 从页面提取到 {len(page_links)} 个链接")
                                # 过滤符合前缀的链接
                                filtered_links = self._filter_urls_by_prefix(page_links)
                                print(f"  🔍 过滤后符合前缀的链接: {len(filtered_links)} 个")
                            
                            discovered.update(filtered_links)
                            
                            # 添加新发现的链接到下一层爬取队列，但限制数量
                            new_links = set(filtered_links) - crawled - set(current_level)
                            
                            # 限制每个页面最多添加20个新链接，避免爆炸式增长
                            if len(new_links) > 20:
                                new_links = list(new_links)[:20]
                                print(f"  ⚠️  限制新链接数量为20个")
                            
                            to_crawl.update(new_links)
                            
                            print(f"  ✅ {url} - 发现 {len(filtered_links)} 个相关链接，添加 {len(new_links)} 个新链接")
                        else:
                            print(f"  ❌ {url} - 爬取失败")
                    
                    except Exception as e:
                        print(f"  ⚠️  {url} - 错误: {e}")
                    
                    crawled.add(url)
                    await asyncio.sleep(0.1)  # 避免请求过快
                    
                    # 限制总的发现URL数量，避免无限增长
                    if len(discovered) > 500:
                        print(f"  ⚠️  已发现 {len(discovered)} 个URL，达到上限，停止发现")
                        return list(discovered)
                
                current_depth += 1
        
        return list(discovered)
    
    def _extract_links_from_html(self, html: str, base_url: str) -> List[str]:
        """从HTML中提取链接"""
        links = []
        
        # 使用更精确的href模式匹配
        href_pattern = r'<a[^>]+href\s*=\s*["\']([^"\'>]+)["\'][^>]*>'
        hrefs = re.findall(href_pattern, html, re.IGNORECASE | re.DOTALL)
        
        for href in hrefs:
            # 跳过空链接和特殊协议
            if not href or href.startswith(('#', 'javascript:', 'mailto:', 'tel:')):
                continue
            
            # 跳过包含引号或其他异常字符的链接
            if '"' in href or "'" in href or href.startswith('data:'):
                continue
            
            # 转换为绝对URL
            try:
                absolute_url = urljoin(base_url, href)
                
                # 清理URL（移除fragment但保留查询参数）
                parsed = urlparse(absolute_url)
                clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                if parsed.query:
                    clean_url += f"?{parsed.query}"
                
                if clean_url not in links and clean_url != base_url:
                    links.append(clean_url)
            except Exception as e:
                continue
        
        return list(set(links))  # 去重
    
    def _filter_urls_by_prefix(self, urls: List[str]) -> List[str]:
        """根据前缀过滤URL"""
        filtered = []
        
        for url in urls:
            parsed = urlparse(url)
            
            # 检查域名是否匹配
            base_parsed = urlparse(self.base_url)
            if parsed.netloc != base_parsed.netloc:
                continue
            
            # 标准化路径前缀
            normalized_prefix = self.url_prefix.strip('/')
            path_to_check = parsed.path.strip('/')
            
            # 更灵活的前缀匹配策略
            is_match = False
            
            # 1. 精确匹配指定前缀或其子路径
            if (path_to_check.startswith(normalized_prefix + '/') or 
                path_to_check == normalized_prefix):
                is_match = True
            
            # 2. 如果前缀包含版本号，也匹配同一项目的其他文档
            elif '/' in normalized_prefix:
                prefix_parts = normalized_prefix.split('/')
                if len(prefix_parts) >= 2:
                    # 例如：spring-ai/reference/1.1 -> 也匹配 spring-ai/reference/api/*
                    base_prefix = '/'.join(prefix_parts[:-1])  # spring-ai/reference
                    if path_to_check.startswith(base_prefix + '/'):
                        # 排除其他版本的文档
                        remaining_path = path_to_check[len(base_prefix) + 1:]
                        # 如果不是其他版本号开头，则匹配
                        if not remaining_path.split('/')[0].replace('.', '').isdigit():
                            is_match = True
            
            if is_match:
                # 排除非内容页面
                if not self._is_content_url(url):
                    continue
                
                filtered.append(url)
        
        return filtered
    
    def _is_content_url(self, url: str) -> bool:
        """判断是否为内容URL（排除搜索、登录等页面）"""
        exclude_patterns = [
            r'/search[/?]',
            r'/login[/?]',
            r'/register[/?]',
            r'/logout[/?]',
            r'/admin[/?]',
            r'\.(css|js|png|jpg|jpeg|gif|svg|ico|pdf|zip)$',
            r'[?&]search=',
            r'[?&]q=',
            r'[?&]query=',
        ]
        
        for pattern in exclude_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return False
        
        return True
    
    def _sanitize_filename(self, url: str, title: str = "") -> str:
        """生成安全的文件名"""
        parsed = urlparse(url)
        path = parsed.path.strip('/')
        
        if title:
            # 使用标题作为文件名
            filename = re.sub(r'[^\w\s-]', '', title).strip()
            filename = re.sub(r'[-\s]+', '-', filename)
        else:
            # 使用URL路径作为文件名
            filename = path.replace('/', '_')
            if not filename:
                filename = 'index'
        
        # 确保文件名不为空且不超过255字符
        filename = filename[:200] if filename else 'page'
        
        # 添加URL hash以避免重复
        url_hash = str(hash(url))[-6:]
        return f"{filename}_{url_hash}.md"
    
    async def crawl_page(self, url: str) -> Optional[Dict]:
        """爬取单个页面，增加重试机制"""
        max_retries = 3
        retry_delay = 5  # 重试间隔5秒
        
        for attempt in range(max_retries):
            try:
                print(f"  🔄 尝试爬取 {url} (第{attempt + 1}次)")
                
                async with AsyncWebCrawler(config=self.browser_config) as crawler:
                    result = await crawler.arun(url, config=self.crawler_config)
                    
                    if not result.success:
                        if attempt < max_retries - 1:
                            print(f"  ⚠️ 爬取失败，{retry_delay}秒后重试...")
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            self.failed_urls.append(url)
                            return None
                    
                    # 提取标题
                    title_match = re.search(r'<title[^>]*>(.*?)</title>', result.html, re.IGNORECASE | re.DOTALL)
                    title = title_match.group(1).strip() if title_match else ""
                    title = re.sub(r'<[^>]+>', '', title)  # 移除HTML标签
                    
                    # 获取markdown内容
                    markdown_content = ""
                    if hasattr(result.markdown, 'fit_markdown'):
                        markdown_content = result.markdown.fit_markdown or result.markdown.raw_markdown
                    elif isinstance(result.markdown, str):
                        markdown_content = result.markdown
                    else:
                        markdown_content = str(result.markdown) if result.markdown else ""
                    
                    # 构建完整的markdown文档
                    full_markdown = self._build_markdown_document(url, title, markdown_content, result)
                    
                    # 保存文件
                    filename = self._sanitize_filename(url, title)
                    file_path = self.output_dir / filename
                    
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(full_markdown)
                    
                    print(f"  ✅ 成功爬取: {title}")
                    return {
                        'url': url,
                        'title': title,
                        'file_path': str(file_path),
                        'content_length': len(markdown_content),
                        'success': True
                    }
            
            except Exception as e:
                if "Timeout" in str(e) and attempt < max_retries - 1:
                    print(f"  ⏰ 超时错误，{retry_delay}秒后重试: {e}")
                    await asyncio.sleep(retry_delay)
                    continue
                elif attempt < max_retries - 1:
                    print(f"  ❌ 爬取错误，{retry_delay}秒后重试: {e}")
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    print(f"  ❌ 爬取失败 {url}: {e}")
                    self.failed_urls.append(url)
                    return None
        
        return None
    
    def _build_markdown_document(self, url: str, title: str, content: str, result) -> str:
        """构建完整的markdown文档"""
        doc_parts = []
        
        # 文档头部
        doc_parts.append(f"# {title}" if title else f"# 页面内容")
        doc_parts.append("")
        doc_parts.append(f"**原始URL:** {url}")
        doc_parts.append(f"**爬取时间:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        if hasattr(result, 'status_code') and result.status_code:
            doc_parts.append(f"**状态码:** {result.status_code}")
        
        doc_parts.append("")
        doc_parts.append("---")
        doc_parts.append("")
        
        # 主要内容
        if content:
            doc_parts.append(content)
        else:
            doc_parts.append("*未能提取到内容*")
        
        # 页面链接信息（如果有）
        if hasattr(result, 'links') and result.links:
            internal_links = result.links.get('internal', [])
            external_links = result.links.get('external', [])
            
            if internal_links or external_links:
                doc_parts.append("")
                doc_parts.append("---")
                doc_parts.append("")
                doc_parts.append("## 页面链接")
                
                if internal_links:
                    doc_parts.append("")
                    doc_parts.append("### 内部链接")
                    for link in internal_links[:10]:  # 限制显示数量
                        doc_parts.append(f"- [{link.get('text', 'Link')}]({link.get('href', '#')})")
                
                if external_links:
                    doc_parts.append("")
                    doc_parts.append("### 外部链接")
                    for link in external_links[:5]:  # 限制显示数量
                        doc_parts.append(f"- [{link.get('text', 'Link')}]({link.get('href', '#')})")
        
        return "\n".join(doc_parts)
    
    async def crawl_all_urls(self, urls: List[str], max_concurrent: int = 5) -> Dict:
        """并发爬取所有URL"""
        if not urls:
            print("❌ 没有URL需要爬取")
            return {
                "total_urls": 0,
                "successful": 0,
                "failed": 0,
                "failed_urls": [],
                "output_directory": str(self.output_dir)
            }
        
        print(f"🚀 开始爬取 {len(urls)} 个页面，并发数: {max_concurrent}")
        
        # 创建信号量控制并发
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def crawl_with_semaphore(url):
            async with semaphore:
                return await self.crawl_page(url)
        
        # 并发执行爬取任务
        start_time = time.time()
        tasks = [crawl_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        end_time = time.time()
        
        # 统计结果
        successful_results = [r for r in results if r and isinstance(r, dict) and r.get('success')]
        failed_count = len(urls) - len(successful_results)
        
        # 生成爬取报告
        report = {
            "crawled_at": datetime.now().isoformat(),
            "base_url": self.base_url,
            "url_prefix": self.url_prefix,
            "total_urls": len(urls),
            "successful": len(successful_results),
            "failed": failed_count,
            "failed_urls": self.failed_urls,
            "crawl_time_seconds": round(end_time - start_time, 2),
            "output_directory": str(self.output_dir),
            "successful_pages": [r for r in successful_results]
        }
        
        # 保存报告
        report_path = self.output_dir / "crawl_report.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\n✨ 爬取完成!")
        print(f"📊 成功: {len(successful_results)}, 失败: {failed_count}, 总计: {len(urls)}")
        print(f"⏱️  耗时: {report['crawl_time_seconds']} 秒")
        print(f"📁 输出目录: {self.output_dir}")
        print(f"📋 详细报告: {report_path}")
        
        return report
    
    async def discover_and_crawl(self, max_urls: int = 500, max_concurrent: int = 5, 
                                use_sitemap: bool = True, use_crawling: bool = True,
                                crawl_depth: int = 2) -> Dict:
        """发现并爬取所有URL"""
        print(f"🔍 开始发现 {self.base_url} 下前缀为 /{self.url_prefix}/ 的页面...")
        
        all_urls = set()
        
        # 方法1: 从sitemap发现URL
        if use_sitemap:
            try:
                sitemap_urls = await self.discover_urls_from_sitemap()
                filtered_sitemap_urls = self._filter_urls_by_prefix(sitemap_urls)
                all_urls.update(filtered_sitemap_urls)
                print(f"✅ 从sitemap发现了 {len(filtered_sitemap_urls)} 个符合条件的页面")
            except Exception as e:
                print(f"⚠️  sitemap发现失败: {e}")
        
        # 方法2: 通过爬取发现URL
        if use_crawling:
            try:
                crawled_urls = await self.discover_urls_by_crawling(max_depth=crawl_depth)
                all_urls.update(crawled_urls)
                print(f"✅ 通过爬取发现了 {len(crawled_urls)} 个页面")
            except Exception as e:
                print(f"⚠️  爬取发现失败: {e}")
        
        # 去重并限制数量
        unique_urls = list(all_urls)[:max_urls]
        print(f"📚 总共发现 {len(all_urls)} 个页面，将爬取前 {len(unique_urls)} 个")
        
        if not unique_urls:
            print("❌ 没有发现任何符合条件的页面")
            return {
                "total_urls": 0,
                "successful": 0,
                "failed": 0,
                "failed_urls": [],
                "output_directory": str(self.output_dir)
            }
        
        # 爬取所有发现的URL
        return await self.crawl_all_urls(unique_urls, max_concurrent)


async def main():
    """主函数 - 示例用法"""
    print("🚀 文档前缀爬虫")
    print("=" * 50)
    
    # 示例配置
    examples = [
        {
            "name": "Python官方文档教程",
            "base_url": "https://docs.python.org",
            "url_prefix": "3/tutorial",
            "output_dir": "output/python_tutorial"
        },
        {
            "name": "FastAPI文档",
            "base_url": "https://fastapi.tiangolo.com",
            "url_prefix": "tutorial",
            "output_dir": "output/fastapi_docs"
        },
        {
            "name": "Django文档",
            "base_url": "https://docs.djangoproject.com",
            "url_prefix": "en/stable/topics",
            "output_dir": "output/django_docs"
        }
    ]
    
    print("请选择要爬取的文档:")
    for i, example in enumerate(examples, 1):
        print(f"{i}. {example['name']} ({example['base_url']}/{example['url_prefix']})")
    print("4. 自定义配置 (输入完整URL)")
    
    try:
        choice = input("\n请输入选项 (1-4): ").strip()
        
        if choice in ['1', '2', '3']:
            config = examples[int(choice) - 1]
            base_url = config['base_url']
            url_prefix = config['url_prefix']
            output_dir = config['output_dir']
            print(f"\n📚 选择: {config['name']}")
        elif choice == '4':
            full_url = input("请输入完整URL (如 https://docs.spring.io/spring-ai/reference/1.1/api/chatclient.html): ").strip()
            
            # 验证URL格式
            if not full_url.startswith(('http://', 'https://')):
                print("❌ 请输入有效的URL (必须以 http:// 或 https:// 开头)")
                return
            
            # 解析URL
            base_url, url_prefix = parse_url_to_base_and_prefix(full_url)
            
            print(f"\n🔍 URL解析结果:")
            print(f"   基础URL: {base_url}")
            print(f"   路径前缀: {url_prefix}")
            
            # 让用户确认或修改
            confirm = input(f"\n是否使用解析结果? (y/n，默认y): ").strip().lower()
            if confirm == 'n':
                base_url = input("请输入基础URL: ").strip()
                url_prefix = input("请输入URL前缀: ").strip()
            
            output_dir = input("请输入输出目录 (默认: output/custom_docs): ").strip() or "output/custom_docs"
        else:
            print("❌ 无效选项")
            return
        
        # 创建爬虫实例
        crawler = DocumentationPrefixCrawler(
            base_url=base_url,
            url_prefix=url_prefix,
            output_dir=output_dir
        )
        
        # 开始爬取
        result = await crawler.discover_and_crawl(
            max_urls=100,  # 限制最大页面数
            max_concurrent=3,  # 并发数
            use_sitemap=True,
            use_crawling=True,
            crawl_depth=2
        )
        
        # 显示结果
        print(f"\n✨ 爬取完成!")
        print(f"📊 成功爬取: {result['successful']} 个页面")
        print(f"❌ 失败: {result['failed']} 个页面")
        print(f"📁 输出目录: {result['output_directory']}")
        
        if result['failed'] > 0:
            print(f"\n⚠️  失败的URL (前5个):")
            for url in result['failed_urls'][:5]:
                print(f"   - {url}")
    
    except KeyboardInterrupt:
        print("\n\n👋 用户取消操作")
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")


if __name__ == "__main__":
    asyncio.run(main())