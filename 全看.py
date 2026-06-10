# coding=utf-8
"""
目标站: 全看电影网  首页: https://www.qkw1.com
更新：彻底修复 API 鉴权，支持 yinghua 路线完美纯接口提取免嗅探直链 (parse: 0)
"""
import re
import urllib.parse
import json
from bs4 import BeautifulSoup
import sys
import requests
import urllib3

# 禁用由于 verify=False 引起的 InsecureRequestWarning 警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    def getDependence(self):
        return []

    def getName(self):
        return "全看电影网"

    def init(self, extend=""):
        self.host = "https://www.qkw1.com"
        # 统一使用手机 UA，兼容性最好
        self.mobile_ua = "Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro Build/AP1A.240505.005) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.6422.165 Mobile Safari/537.36"
        self.headers = {
            "User-Agent": self.mobile_ua,
            "Referer": self.host,
            "Connection": "keep-alive"
        }

    def _get(self, url):
        """带 SSL 错误容错的 HTTP GET 请求封装"""
        try:
            res = requests.get(url, headers=self.headers, verify=False, timeout=10)
            res.encoding = 'utf-8'
            return res.text
        except requests.exceptions.SSLError:
            if url.startswith("https://"):
                try:
                    res = requests.get(url.replace("https://", "http://"), headers=self.headers, verify=False, timeout=10)
                    res.encoding = 'utf-8'
                    return res.text
                except Exception:
                    pass
            return ""
        except Exception:
            return ""

    def _parse_vod_list(self, html):
        """【结构优化】提取通用的视频列表解析逻辑，减少代码冗余"""
        if not html:
            return []
        
        soup = BeautifulSoup(html, 'html.parser')
        vod_list = []
        for a in soup.select('.stui-vodlist__item a.stui-vodlist__thumb'):
            href = a.get('href', '')
            vod_id_match = re.search(r'/qkwtv/(\d+)\.html', href)
            if not vod_id_match:
                continue
            
            pic = a.get('data-original', '')
            if pic.startswith('//'): pic = 'https:' + pic
            elif pic.startswith('/'): pic = self.host + pic
            
            rem_tag = a.select_one('.pic-text')
            vod_list.append({
                "vod_id": vod_id_match.group(1),
                "vod_name": a.get('title', '').strip(),
                "vod_pic": pic,
                "vod_remarks": rem_tag.text.strip() if rem_tag else ''
            })
        return vod_list

    def homeContent(self, filter):
        classes = [
            {"type_id": "dy", "type_name": "电影"},
            {"type_id": "tv", "type_name": "连续剧"},
            {"type_id": "zy", "type_name": "综艺"},
            {"type_id": "dm", "type_name": "动漫"},
            {"type_id": "duanju", "type_name": "短剧"}
        ]
        
        filters = {
            "zy": [
                {"key": "area", "name": "地区", "value": [{"n": "全部", "v": ""}, {"n": "大陆", "v": "大陆"}, {"n": "中国香港", "v": "中国香港"}, {"n": "中国台湾", "v": "中国台湾"}, {"n": "美国", "v": "美国"}, {"n": "韩国", "v": "韩国"}, {"n": "日本", "v": "日本"}, {"n": "泰国", "v": "泰国"}, {"n": "新加坡", "v": "新加坡"}]},
                {"key": "year", "name": "年份", "value": [{"n": "全部", "v": ""}, {"n": "2025", "v": "2025"}, {"n": "2024", "v": "2024"}, {"n": "2023", "v": "2023"}, {"n": "2022", "v": "2022"}, {"n": "2021", "v": "2021"}, {"n": "2020", "v": "2020"}]}
            ],
            "dm": [
                {"key": "area", "name": "地区", "value": [{"n": "全部", "v": ""}, {"n": "大陆", "v": "大陆"}, {"n": "日本", "v": "日本"}, {"n": "美国", "v": "美国"}]},
                {"key": "year", "name": "年份", "value": [{"n": "全部", "v": ""}, {"n": "2025", "v": "2025"}, {"n": "2024", "v": "2024"}, {"n": "2023", "v": "2023"}, {"n": "2022", "v": "2022"}]}
            ],
            "duanju": [{"key": "sort", "name": "排序", "value": [{"n": "时间", "v": "time"}, {"n": "人气", "v": "hits"}, {"n": "评分", "v": "score"}]}],
            "dy": [{"key": "class", "name": "类型", "value": [{"n": "全部", "v": "dy"}, {"n": "动作片", "v": "dongzuo"}, {"n": "喜剧片", "v": "xiju"}, {"n": "爱情片", "v": "aiqing"}, {"n": "科幻片", "v": "kehuan"}]}],
            "tv": [{"key": "class", "name": "类型", "value": [{"n": "全部", "v": "tv"}, {"n": "国产剧", "v": "guochan"}, {"n": "港台剧", "v": "gangtai"}, {"n": "日韩剧", "v": "rihan"}]}]
        }
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        html = self._get(self.host)
        return {"list": self._parse_vod_list(html)}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1
        pgStr = str(pg) if pg > 1 else ''
        
        params = [tid, '', '', '', '', '', '', '', pgStr, '', '', '']
        if 'area' in extend: params[1] = urllib.parse.quote(extend['area'])
        if 'sort' in extend: params[2] = extend['sort']
        if 'class' in extend: params[0] = extend['class']
        if 'year' in extend: params[11] = extend['year']
        
        url = f"{self.host}/qkwshow/{'-'.join(params)}.html"
        html = self._get(url)
        vod_list = self._parse_vod_list(html)
        
        pagecount = pg + 1 if vod_list else pg
        return {"list": vod_list, "page": pg, "pagecount": pagecount}

    def detailContent(self, ids):
        vod_id = ids[0]
        url = f"{self.host}/qkwtv/{vod_id}.html"
        html = self._get(url)
        
        vod = {
            "vod_id": vod_id,
            "vod_name": "",
            "vod_pic": "",
            "vod_content": "",
            "vod_play_from": "",
            "vod_play_url": ""
        }

        if not html:
            return {"list": [vod]}

        soup = BeautifulSoup(html, 'html.parser')
        title_tag = soup.select_one('.stui-content__detail .title strong')
        if title_tag: vod["vod_name"] = title_tag.text.strip()

        pic_tag = soup.select_one('.stui-content__thumb .pic img')
        if pic_tag:
            pic = pic_tag.get('data-original', '')
            if pic.startswith('//'): pic = 'https:' + pic
            elif pic.startswith('/'): pic = self.host + pic
            vod["vod_pic"] = pic

        desc_tag = soup.select_one('.stui-content__detail .desc')
        if desc_tag: vod["vod_content"] = desc_tag.text.strip()

        play_froms = [head.text.strip() for head in soup.select('.stui-pannel__head .title') if '源' in head.text]
        play_urls = []
        
        for playlist in soup.select('.stui-content__playlist'):
            episodes = []
            for a in playlist.select('li a'):
                ep_id_match = re.search(r'/qkwplay/([\d-]+)\.html', a.get('href', ''))
                if ep_id_match:
                    episodes.append(f"{a.text.strip()}${ep_id_match.group(1)}")
            if episodes:
                play_urls.append("#".join(episodes))

        vod["vod_play_from"] = "$$$".join(play_froms)
        vod["vod_play_url"] = "$$$".join(play_urls)

        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        pgStr = str(pg) if pg > 1 else ''
        key_encoded = urllib.parse.quote(key)
        
        url = f"{self.host}/qkwsearch/{key_encoded}----------{pgStr}---.html"
        html = self._get(url)
        vod_list = self._parse_vod_list(html)
        
        pagecount = pg + 1 if vod_list else pg
        return {"list": vod_list, "page": pg, "pagecount": pagecount}

    def playerContent(self, flag, id, vipFlags):
        """【结构优化】扁平化处理，提前 return，消除深层代码嵌套"""
        play_url = f"{self.host}/qkwplay/{id}.html"
        parser_host = "https://zyz-omtcqq-com-oss-cn-hangzhou-shanghai-yys-valipl-vip-cp11.xmsu8.top"
        
        try:
            session = requests.Session()
            session.verify = False
            
            # 第一步：获取最新网页 player_aaaa 数据
            res_page = session.get(play_url, headers=self.headers, timeout=10).text
            if 'player_aaaa' not in res_page:
                res_page = session.get(play_url, headers=self.headers, timeout=10).text
                
            match = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', res_page, re.IGNORECASE | re.DOTALL)
            if not match:
                return {"parse": 1, "url": play_url, "header": self.headers}
                
            player = json.loads(match.group(1))
            vid_url = player.get("url", "")
            vid_data = player.get("play_data") or player.get("data", "")
            vid_type = player.get("from", "yinghua")
            
            if not (vid_url and vid_data):
                return {"parse": 1, "url": play_url, "header": self.headers}

            # 第二步：获取解析器 iframe 提取动态 token
            safe_url = urllib.parse.quote(vid_url)
            safe_data = urllib.parse.quote(vid_data)
            iframe_url = f"{parser_host}/index.php?url={safe_url}&type={vid_type}&data={safe_data}"
            
            iframe_headers = {
                "User-Agent": self.mobile_ua,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Referer": play_url
            }
            res_iframe = session.get(iframe_url, headers=iframe_headers, timeout=10).text
            
            def extract_config(name):
                m = re.search(r'["\']' + name + r'["\']\s*:\s*["\']([^"\']*)["\']', res_iframe, re.IGNORECASE)
                return m.group(1) if m else ""
                
            config_url = extract_config("url")
            time_val = extract_config("time")
            key_val = extract_config("key")
            vkey_val = extract_config("vkey")
            
            # 若关键 Token 获取失败，直接返回 iframe 交给底层去嗅探
            if not (config_url and time_val and vkey_val):
                return {"parse": 1, "url": iframe_url, "header": {"User-Agent": self.mobile_ua, "Referer": play_url}}
                
            # 第三步：直捣黄龙，请求 mizhi_json.php
            api_url = f"{parser_host}/admin/mizhi_json.php"
            payload = {
                "url": config_url,
                "time": time_val,
                "key": key_val,
                "vkey": vkey_val
            }
            
            api_headers = {
                "User-Agent": self.mobile_ua,
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "Origin": parser_host,
                "X-Requested-With": "XMLHttpRequest",
                "Referer": iframe_url
            }
            
            res_api = session.post(api_url, data=payload, headers=api_headers, allow_redirects=False, timeout=10)
            
            # 成功拦截 302 重定向直链
            if res_api.status_code in [301, 302]:
                redirect_url = res_api.headers.get('Location', '')
                if redirect_url:
                    return {"parse": 0, "url": redirect_url, "header": {"User-Agent": self.mobile_ua}}
            
            # 处理 200 返回 JSON 直链的情况
            if res_api.status_code == 200:
                res_json = res_api.json()
                real_url = res_json.get("url") or res_json.get("json_url")
                if str(res_json.get("code")) == "200" and real_url:
                    return {"parse": 0, "url": real_url.replace('\\/', '/'), "header": {"User-Agent": self.mobile_ua}}

            # Token提取成功但接口出错，兜底 iframe
            return {"parse": 1, "url": iframe_url, "header": {"User-Agent": self.mobile_ua, "Referer": play_url}}

        except Exception:
            pass

        # 终极兜底：让 TVBox WebView 嗅探原网页
        return {"parse": 1, "url": play_url, "header": self.headers}
