import requests
from bs4 import BeautifulSoup
import os
import urllib.parse
from urllib.parse import urljoin
import time
import hashlib
from concurrent.futures import ThreadPoolExecutor
import logging

class CityUDGScraper:
    def __init__(self):
        self.base_url = "https://www.cityu-dg.edu.cn"
        self.visited_urls = set()
        self.session = requests.Session()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        # 设置保存目录
        self.data_dir = "cityu_data"
        self.text_dir = os.path.join(self.data_dir, "text")
        self.images_dir = os.path.join(self.data_dir, "images")
        self._setup_directories()
        
        # 设置日志
        self._setup_logging()

    def _setup_directories(self):
        """创建必要的目录结构"""
        for dir_path in [self.text_dir, self.images_dir]:
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)

    def _setup_logging(self):
        """设置日志配置"""
        logging.basicConfig(
            filename='scraper.log',
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _is_valid_url(self, url):
        """检查URL是否属于目标网站域名"""
        return url.startswith(self.base_url)

    def _get_file_name(self, url, content_type="text"):
        """生成文件名"""
        hash_name = hashlib.md5(url.encode()).hexdigest()
        if content_type == "text":
            return f"{hash_name}.txt"
        return f"{hash_name}.{content_type}"

    def download_image(self, img_url):
        """下载图片"""
        try:
            if not self._is_valid_url(img_url):
                img_url = urljoin(self.base_url, img_url)
                
            response = self.session.get(img_url, headers=self.headers)
            if response.status_code == 200:
                file_name = self._get_file_name(img_url, "jpg")
                file_path = os.path.join(self.images_dir, file_name)
                
                with open(file_path, 'wb') as f:
                    f.write(response.content)
                self.logger.info(f"Downloaded image: {img_url}")
                return file_path
        except Exception as e:
            self.logger.error(f"Error downloading image {img_url}: {str(e)}")
        return None

    def save_text_content(self, url, content):
        """保存文本内容"""
        try:
            file_name = self._get_file_name(url)
            file_path = os.path.join(self.text_dir, file_name)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(f"URL: {url}\n\n")
                f.write(content)
            self.logger.info(f"Saved text content: {url}")
        except Exception as e:
            self.logger.error(f"Error saving text for {url}: {str(e)}")

    def extract_content(self, url, html):
        """提取页面内容"""
        soup = BeautifulSoup(html, 'html.parser')
        
        # 提取文本内容
        text_content = []
        for tag in soup.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']):
            if tag.text.strip():
                text_content.append(tag.text.strip())
        
        # 保存文本内容
        if text_content:
            self.save_text_content(url, "\n\n".join(text_content))
        
        # 下载图片
        for img in soup.find_all('img'):
            img_url = img.get('src')
            if img_url:
                self.download_image(img_url)
        
        # 提取链接
        links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            full_url = urljoin(self.base_url, href)
            if self._is_valid_url(full_url) and full_url not in self.visited_urls:
                links.append(full_url)
        
        return links

    def crawl_page(self, url):
        """爬取单个页面"""
        try:
            if url in self.visited_urls:
                return []
            
            self.visited_urls.add(url)
            response = self.session.get(url, headers=self.headers)
            
            if response.status_code == 200:
                self.logger.info(f"Crawling: {url}")
                return self.extract_content(url, response.text)
            else:
                self.logger.warning(f"Failed to fetch {url}: {response.status_code}")
        except Exception as e:
            self.logger.error(f"Error crawling {url}: {str(e)}")
        return []

    def start_crawling(self, max_pages=100):
        """开始爬取网站"""
        try:
            urls_to_crawl = [self.base_url]
            
            with ThreadPoolExecutor(max_workers=5) as executor:
                while urls_to_crawl and len(self.visited_urls) < max_pages:
                    current_url = urls_to_crawl.pop(0)
                    new_urls = executor.submit(self.crawl_page, current_url).result()
                    
                    # 添加新发现的URL到待爬取列表
                    for url in new_urls:
                        if url not in self.visited_urls and url not in urls_to_crawl:
                            urls_to_crawl.append(url)
                    
                    # 控制爬取速度
                    time.sleep(1)
            
            self.logger.info(f"Crawling completed. Total pages crawled: {len(self.visited_urls)}")
        except Exception as e:
            self.logger.error(f"Error in crawling process: {str(e)}")

if __name__ == "__main__":
    # 创建爬虫实例并开始爬取
    scraper = CityUDGScraper()
    scraper.start_crawling(max_pages=200)  # 设置最大爬取页面数