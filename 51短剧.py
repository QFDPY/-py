# coding=utf-8
import json, re, requests, base64, uuid, urllib.parse
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from base.spider import Spider

class Spider(Spider):
    def __init__(self):
        self.name = "51短剧"
        self.host = "https://51hub.com"
        self.header = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
            "X-Requested-With": "XMLHttpRequest"
        }
        self.session = requests.Session()
        self.session.headers.update(self.header)
        self.oauth_id = ""
        self.token = ""
        self.video_key, self.video_iv = b'2acf7e91e9864673', b'1c29882d3ddfcfd6'
        self.img_key, self.img_iv = b'f5d965df75336270', b'97b60394abc2fbe1'

    def getName(self): return self.name
    def init(self, extend=''): pass

    def get_oauth_id(self):
        if self.oauth_id: return self.oauth_id
        try:
            self.oauth_id = self.session.get(f"{self.host}/api/oauth/id", timeout=5).json().get("oauth_id", "")
        except: pass
        if not self.oauth_id:
            try:
                r = self.session.get(f"{self.host}/", timeout=5)
                m = re.search(r'OAUTH_ID[=:]["\']?([a-f0-9-]+)["\']?', r.text, re.I)
                self.oauth_id = self.session.cookies.get('OAUTH_ID') or (m.group(1) if m else "")
            except: pass
        self.oauth_id = self.oauth_id or str(uuid.uuid4())
        return self.oauth_id

    def get_proxy_pic(self, pic_url):
        if not pic_url or pic_url.startswith(('blob:', 'data:')): return pic_url
        return f"proxy://do=py&site={self.name}&type=img&url={base64.b64encode(pic_url.encode()).decode()}"

    def parse_videos(self, html):
        videos = []
        for id_m, blk, name in re.findall(r'<a[^>]*href="/(?:video|play)(?:\?id=|/)(\d+)"[^>]*>([\s\S]*?)<h3[^>]*>([\s\S]*?)</h3>', html or "", re.I):
            name = re.sub(r'<[^>]+>', '', name).strip()
            if not name: continue
            pic_m = re.search(r'data-src="([^"]+)"', blk) or re.search(r'<img[^>]*src="([^"]+)"', blk, re.I)
            videos.append({"vod_id": id_m, "vod_name": name, "vod_pic": self.get_proxy_pic(pic_m.group(1) if pic_m else ""), "vod_remarks": ""})
        return videos

    def homeContent(self, filter):
        return {"class": [{"type_id": "0-0-0-0-0-0", "type_name": "全部短剧"}, {"type_id": "0-0-0-1-0-0", "type_name": "男频"}, {"type_id": "0-0-0-2-0-0", "type_name": "女频"}]}

    def homeVideoContent(self):
        try: return {"list": self.parse_videos(self.session.get(f"{self.host}/", timeout=10).text)}
        except: return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1
        url = f"{self.host}/new-theater-category/{tid}" + (f"/page/{pg}" if pg > 1 else "")
        try: return {"list": self.parse_videos(self.session.get(url, timeout=10).text), "page": pg, "pagecount": 999}
        except: return {"list": [], "page": pg}

    def detailContent(self, ids):
        try:
            res = self.session.post(f"{self.host}/video/videolist", data={"id": int(ids[0]), "page": 0, "oauth_id": self.get_oauth_id(), "token": self.token}, headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}, timeout=10).json()
            dec = unpad(AES.new(self.video_key, AES.MODE_CBC, self.video_iv).decrypt(base64.b64decode(res.get("data", ""))), AES.block_size)
            data = json.loads(dec.decode('utf-8'))
            
            info = (data.get("list") or data.get("data", {}).get("list", [{}]))[0]
            if not info: return {"list": []}
            
            urls = []
            for ep in info.get("episodeAll", []):
                if ep.get("video_url"):
                    t = ep.get("episode_title") or "第{}集".format(ep.get('sort'))
                    urls.append(f"{t}${ep.get('video_url')}")
                    
            return {"list": [{
                "vod_id": ids[0],
                "vod_name": info.get("drama_name") or info.get("video_title") or "短剧",
                "vod_pic": self.get_proxy_pic(info.get("cover_img") or info.get("first_img") or ""),
                "vod_content": info.get("description", ""),
                "vod_actor": " ".join([a.get("name", "") for a in info.get("actorList", [])]) if info.get("actorList") else "",
                "vod_play_from": "51短剧",
                "vod_play_url": "#".join(urls)
            }]}
        except: return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        url = id.split("$")[1] if "$" in id else id
        return {"parse": 0, "url": url} if url.startswith(('http', 'https')) else {"parse": 1, "url": ""}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        url = f"{self.host}/search/{urllib.parse.quote(key)}" + (f"/page/{pg}" if pg > 1 else "")
        try:
            html = self.session.get(url, timeout=10).text
            v = []
            for card in re.findall(r'<div class="video-card[\s\S]*?</div>\s*</div>\s*(?=<div class="video-card|$)', html, re.I):
                id_m = re.search(r'href="/video/(\d+)"', card, re.I)
                name_m = re.search(r'<h3[^>]*>([\s\S]*?)</h3>', card, re.I)
                if not (id_m and name_m): continue
                pic_m = re.search(r'data-src="([^"]+)"', card) or re.search(r'<img[^>]*src="([^"]+)"', card, re.I)
                rem_m = re.search(r'<span class="text-white[^"]*">([\d.]+万?热度)</span>', card) or re.search(r'收藏(\d+)', card)
                v.append({
                    "vod_id": id_m.group(1), 
                    "vod_name": name_m.group(1).strip(), 
                    "vod_pic": self.get_proxy_pic(pic_m.group(1) if pic_m else ""), 
                    "vod_remarks": rem_m.group(1) if rem_m else ""
                })
            
            pm = re.search(r'第\s*\d+\s*/\s*(\d+)\s*页', html)
            return {"list": v, "page": pg, "pagecount": int(pm.group(1)) if pm else pg}
        except: return {"list": [], "page": pg}

    def localProxy(self, params):
        if params.get('type') == 'img':
            try:
                res = self.session.get(base64.b64decode(params.get('url')).decode(), headers={'Accept': 'image/avif,image/webp,image/*,*/*;q=0.8'}, timeout=10)
                if res.status_code == 200:
                    dec = AES.new(self.img_key, AES.MODE_CBC, self.img_iv).decrypt(res.content)
                    try: dec = unpad(dec, AES.block_size)
                    except: pass
                    mime = "image/png" if dec.startswith(b'\x89PNG') else "image/gif" if dec.startswith(b'GIF') else "image/webp" if b'WEBP' in dec[:16] else "image/jpeg"
                    return [200, mime, dec]
            except: pass
        return [404, "text/plain", "Not Found"]
