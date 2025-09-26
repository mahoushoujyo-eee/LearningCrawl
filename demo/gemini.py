from crawl4ai import Crawl4ai
import os

# --- 1. 配置爬取参数 ---

# 定义输出文件夹
OUTPUT_FOLDER = "crawled_markdown"

# 目标网站的起始 URL
# crawl4ai 会从这个页面开始，寻找其他链接
STARTING_URL = "https://docs.python.org/3/library/index.html"

# [关键] 指定只爬取 URL 包含此前缀的页面
# 这是实现你需求的核心参数
URL_PREFIX = "https://docs.python.org/3/library/"

# --- 2. 初始化爬虫 ---

# 确保输出目录存在
if not os.path.exists(OUTPUT_FOLDER):
    os.makedirs(OUTPUT_FOLDER)

# 初始化 Crawl4ai，并指定结果保存的文件夹
crawler = Crawl4ai(output_folder=OUTPUT_FOLDER)

# --- 3. 运行爬虫 ---

print(f"🚀 开始爬取...")
print(f"   - 起始页面: {STARTING_URL}")
print(f"   - URL 前缀限制: {URL_PREFIX}")
print(f"   - 输出格式: Markdown")
print(f"   - 结果将保存在: ./{OUTPUT_FOLDER}/")

# 调用 run 方法开始执行
# - target_urls: 起始页面列表
# - url_prefix:  URL 前缀过滤
# - output_format: "markdown" 表示将内容转换为 Markdown
# - max_depth: 控制爬取深度，避免无限爬取。例如 3 表示从起始页最多点击 3 次链接。
# - user_agent: 设置一个友好的 User-Agent，模拟浏览器访问，避免被屏蔽
results = crawler.run(
    target_urls=[STARTING_URL],
    url_prefix=URL_PREFIX,
    output_format="markdown",
    max_depth=3,
    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
)

print("\n✅ 爬取完成！")
print(f"总共处理了 {len(results)} 个页面。")
print(f"Markdown 文件已保存在 '{OUTPUT_FOLDER}' 文件夹中。")