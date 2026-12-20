import requests
import urllib3
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
import pandas as pd
from selenium.webdriver.support.ui import Select
import time
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options


# 捲動視窗
def chrome_scroll_by(chrome, start, end, step=500, delay=0.5):
    while start < end:
        chrome.execute_script(f"window.scrollBy({start}, {start+step})")
        if start + step > end:
            step = end - start

        start += step
        print(start)
        time.sleep(delay)


# 輸入搜尋
def chrome_send_keys(elem, keyword, sec=2, enter=False):
    try:
        elem.click()
        elem.clear()
        time.sleep(sec)
        elem.send_keys(keyword)
        if enter:
            elem.send_keys(Keys.ENTER)
    except Exception as e:
        print(f"錯誤原因：{e}")


# 取得瀏覽器
def get_chrome(url: str, headless: bool = False):
    chrome = None
    options = Options()

    if headless:
        # 新版無頭模式，行為與真實瀏覽器最接近
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        # 避免部分網站在無頭模式下因視窗過小而版面跑掉或擋元素
        options.add_argument("--window-size=1920,1080")

    try:
        chrome = webdriver.Chrome(options=options)
        chrome.get(url)
        return chrome

    except Exception as e:
        print(f"錯誤原因：{e}")
        if chrome:
            chrome.quit()
        return None


def get_soup(url, timeout=10):
    # 關閉 verify=False 帶來的 SSL 警告訊息
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    }

    try:
        # timeout 逾時設定
        # verify=False 跳過 SSL 憑證檢查
        resp = requests.get(url, headers=headers, timeout=timeout, verify=False)
        # 編碼設定：強制指定編碼，避免中文亂碼
        resp.encoding = "utf-8"
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "lxml")

            return soup

    except Exception as e:
        print(f"錯誤原因：{e}")

    return None


# 判定是否本地運行
if __name__ == "__main__":
    url = "https://www.yahoo.com.tw"
    print(get_soup(url))
