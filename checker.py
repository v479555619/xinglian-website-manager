# -*- coding: utf-8 -*-
"""
网站检测模块
负责检测网站TDK违规内容、跳转行为和网站故障
"""
import re
import time
import requests
import chardet
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
from datetime import datetime

# 默认违规关键词库
DEFAULT_VIOLATION_KEYWORDS = [
    # 赌博类
    "赌博", "博彩", "棋牌", "娱乐城", "真人娱乐", "体育投注", "赔率",
    "时时彩", "六合彩", "百家乐", "龙虎斗", "轮盘", "老虎机", "下注",
    "投注", "开奖", "中奖", "彩金", "赌场", "casino", "gambling", "betting",
    # 色情类
    "色情", "成人", "黄色", "一夜情", "援交", "裸聊", "AV女优",
    "成人电影", "情趣", "porn", "adult", "sex", "nude",
    # 诈骗类
    "钓鱼", "诈骗", "刷单", "代开发票", "发票办理", "办理证件",
    "黑客", "木马", "病毒下载",
    # 违禁品
    "走私", "违禁品", "枪支", "弹药", "毒品", "迷药", "麻醉枪",
    # 其他
    "代孕", "办证", "刻章", "出售身份证", "银行卡套现",
]

# 常见跳转检测JS模式
REDIRECT_JS_PATTERNS = [
    r'window\.location\s*[.\[]\s*href\s*\]?\s*=',
    r'window\.location\s*=',
    r'window\.location\.replace\s*\(',
    r'window\.location\.assign\s*\(',
    r'location\.href\s*=',
    r'location\.replace\s*\(',
    r'location\.assign\s*\(',
    r'top\.location\s*[.\[]\s*href\s*\]?\s*=',
    r'document\.location\s*=',
    r'document\.URL\s*=',
    r'self\.location\s*=',
    r'location\s*=\s*["\']',
]

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}


class WebsiteChecker:
    """网站检测器"""

    def __init__(self, violation_keywords=None, timeout=15):
        self.violation_keywords = violation_keywords or DEFAULT_VIOLATION_KEYWORDS
        self.timeout = timeout

    def check_website(self, url):
        """
        检测网站，返回检测结果字典
        """
        result = {
            'url': url,
            'status': 'ok',
            'title': '',
            'description': '',
            'keywords': '',
            'final_url': '',
            'has_redirect': False,
            'redirect_type': '',
            'redirect_to': '',
            'violation_keywords_found': [],
            'error_message': '',
            'response_time': 0,
            'http_status': 0,
            'check_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'issues': [],
        }

        # 规范化URL
        original_url = url.strip()
        if not original_url.startswith('http'):
            original_url = 'https://' + original_url

        try:
            start_time = time.time()
            response = requests.get(
                original_url,
                timeout=self.timeout,
                allow_redirects=True,
                headers=HEADERS,
                verify=False
            )
            result['response_time'] = round(time.time() - start_time, 2)
            result['http_status'] = response.status_code
            result['final_url'] = response.url

            # 正确识别网页编码，解决中文乱码问题
            response.encoding = self._detect_encoding(response)

            # 检测HTTP跳转（域名变化）
            original_domain = self._get_domain(original_url)
            final_domain = self._get_domain(response.url)
            if original_domain != final_domain:
                result['has_redirect'] = True
                result['redirect_type'] = 'HTTP跳转'
                result['redirect_to'] = response.url
                result['status'] = 'warning'
                result['issues'].append(
                    f"网站发生HTTP跳转：{original_domain} → {final_domain}"
                )

            # 解析HTML
            html = response.text
            soup = BeautifulSoup(html, 'html.parser')

            # 提取TDK
            title_tag = soup.find('title')
            result['title'] = title_tag.get_text(strip=True) if title_tag else ''

            desc_tag = soup.find('meta', attrs={'name': 'description'}) or \
                       soup.find('meta', attrs={'name': 'Description'})
            result['description'] = desc_tag.get('content', '').strip() if desc_tag else ''

            kw_tag = soup.find('meta', attrs={'name': 'keywords'}) or \
                     soup.find('meta', attrs={'name': 'Keywords'})
            result['keywords'] = kw_tag.get('content', '').strip() if kw_tag else ''

            # 检测Meta Refresh跳转
            meta_refresh = soup.find('meta', attrs={'http-equiv': re.compile(r'refresh', re.I)})
            if meta_refresh:
                content = meta_refresh.get('content', '')
                redirect_match = re.search(r'url\s*=\s*["\']?(.*?)["\']?\s*$', content, re.I)
                if redirect_match:
                    redirect_url = redirect_match.group(1).strip().strip('"\'')
                    redirect_url = urljoin(original_url, redirect_url)
                    redirect_domain = self._get_domain(redirect_url)
                    if redirect_domain and redirect_domain != original_domain:
                        result['has_redirect'] = True
                        result['redirect_type'] = 'Meta Refresh跳转'
                        result['redirect_to'] = redirect_url
                        result['status'] = 'warning'
                        result['issues'].append(
                            f"网站通过Meta Refresh跳转到第三方：{redirect_domain}"
                        )
                    elif redirect_domain and redirect_domain == original_domain:
                        result['has_redirect'] = True
                        result['redirect_type'] = 'Meta Refresh跳转(同域名)'
                        result['issues'].append("网站通过Meta Refresh跳转(同域名)")

            # 检测JavaScript跳转
            scripts = soup.find_all('script')
            full_script_text = ''
            for script in scripts:
                if script.string:
                    full_script_text += script.string + '\n'

            for pattern in REDIRECT_JS_PATTERNS:
                matches = re.findall(pattern + r'\s*["\']?(https?://[^"\'>\s]+)', full_script_text, re.I)
                for match_url in matches:
                    redirect_domain = self._get_domain(match_url)
                    if redirect_domain and redirect_domain != original_domain:
                        result['has_redirect'] = True
                        result['redirect_type'] = 'JavaScript跳转'
                        result['redirect_to'] = match_url
                        result['status'] = 'warning'
                        result['issues'].append(
                            f"网站通过JavaScript跳转到第三方：{redirect_domain}"
                        )
                        break

            # 如果发现JS跳转代码但没有提取到URL，也标记
            if not result['has_redirect']:
                for pattern in REDIRECT_JS_PATTERNS:
                    if re.search(pattern, full_script_text, re.I):
                        result['has_redirect'] = True
                        result['redirect_type'] = 'JavaScript跳转代码'
                        result['status'] = 'warning'
                        result['issues'].append("网站包含JavaScript跳转代码，可能跳转到第三方")
                        break

            # 检测违规关键词（在TDK中）
            tdk_text = f"{result['title']} {result['description']} {result['keywords']}"
            for keyword in self.violation_keywords:
                if keyword.lower() in tdk_text.lower():
                    result['violation_keywords_found'].append(keyword)

            if result['violation_keywords_found']:
                result['status'] = 'error'
                result['issues'].append(
                    f"TDK中发现违规关键词：{', '.join(result['violation_keywords_found'])}"
                )

            # 检测HTTP状态码
            if response.status_code >= 400:
                result['status'] = 'error'
                result['error_message'] = f'HTTP状态码 {response.status_code}'
                result['issues'].append(f"网站返回错误状态码：{response.status_code}")

            # 检测标题是否为空或异常
            if not result['title']:
                result['issues'].append("网站标题为空，可能页面异常")
                if result['status'] == 'ok':
                    result['status'] = 'warning'

        except requests.exceptions.Timeout:
            result['status'] = 'error'
            result['error_message'] = '连接超时（网站可能无法访问）'
            result['issues'].append("连接超时，网站可能无法访问或响应过慢")
        except requests.exceptions.ConnectionError as e:
            result['status'] = 'error'
            result['error_message'] = '连接失败（网站可能已宕机）'
            result['issues'].append(f"连接失败，网站可能已宕机：{str(e)[:100]}")
        except requests.exceptions.SSLError:
            result['status'] = 'error'
            result['error_message'] = 'SSL证书错误'
            result['issues'].append("SSL证书错误，网站可能存在安全风险")
        except Exception as e:
            result['status'] = 'error'
            result['error_message'] = str(e)[:200]
            result['issues'].append(f"检测异常：{str(e)[:100]}")

        return result

    def _get_domain(self, url):
        """提取域名"""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            # 去掉www前缀进行比较
            if domain.startswith('www.'):
                domain = domain[4:]
            return domain
        except Exception:
            return ''

    def _detect_encoding(self, response):
        """
        智能检测网页编码，解决中文网站乱码问题
        优先级：HTTP头Content-Type > HTML meta标签 > chardet自动检测 > UTF-8兜底
        """
        # 1. 优先检查HTTP响应头中的charset
        content_type = response.headers.get('Content-Type', '').lower()
        if 'charset=' in content_type:
            charset = content_type.split('charset=')[-1].strip().strip('"\'').split(';')[0].strip()
            if charset:
                try:
                    charset.encode('test')  # 验证编码名是否有效
                    return charset
                except (LookupError, AttributeError):
                    pass

        # 2. 检查HTML meta标签中的charset（前4KB足以包含head）
        raw_bytes = response.content[:4096]
        meta_match = re.search(
            rb'<meta[^>]+charset\s*=\s*["\']?([\w-]+)', raw_bytes, re.I
        )
        if meta_match:
            charset = meta_match.group(1).decode('ascii', errors='ignore').strip()
            if charset:
                try:
                    'test'.encode(charset)
                    return charset
                except LookupError:
                    pass

        # 3. 使用chardet自动检测编码
        try:
            detected = chardet.detect(response.content)
            if detected and detected['encoding'] and detected['confidence'] > 0.5:
                return detected['encoding']
        except Exception:
            pass

        # 4. 兜底使用apparent_encoding（requests内置的检测）
        if response.apparent_encoding:
            return response.apparent_encoding

        # 5. 最终兜底UTF-8
        return 'utf-8'
