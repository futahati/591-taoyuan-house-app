# 1. 標準庫（Standard library）
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import random
import sqlite3
import time

# 2. 第三方套件（Third-party packages）
from bs4 import BeautifulSoup, Comment, Tag
import pandas as pd
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# 3. 專案自訂模組（Local / project imports）
from tools import get_chrome


# 爬取每一頁資料明細
def get_house_page(url, timeout=20):
    chrome = None
    datas = []

    try:
        delay = random.randint(1, 3)
        print(f"{url} 等待 {delay}秒 中....")
        time.sleep(delay)

        # headless=True(新版無頭模式，行為與真實瀏覽器最接近)
        chrome = get_chrome(url, headless=True)
        print("等待中")
        WebDriverWait(chrome, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ware-item"))
        )
        soup = BeautifulSoup(chrome.page_source, "lxml")
        houses = soup.find_all("div", class_="ware-item")
        count = 0

        for i, house in enumerate(houses, 1):
            try:
                link = (
                    house.find("div", class_="ware-item__header").find("a").get("href")
                )
                title = house.find("div", class_="ware-item__header").text.strip()

                # 處理社區名稱，沒有時，賦予None(1219修改)
                community_el = house.find("div", class_="ware-item__location").find(
                    "a", class_="ware-item__community-link"
                )
                community = community_el.text.strip() if community_el else None

                section = (
                    house.find("span", class_="ware-item__section")
                    .text.strip()
                    .replace("-", "")
                )

                address = house.find("span", class_="ware-item__address").text.strip()

                # 1219修改
                total_price = house.find("div", class_="ware-item__price").text.strip()
                price_el = house.find("div", class_="ware-item__price-section")
                parts = (
                    price_el.get_text(strip=True)
                    .replace("(", "")
                    .replace(")", "")
                    .split()
                    if price_el
                    else []
                )
                # 依長度安全取值，避免 IndexError
                parking_note = parts[1] if len(parts) > 1 else None
                unit_price = parts[2] if len(parts) > 2 else None

                # 1219修改
                attrs_el = house.find("div", class_="ware-item__attrs")
                data = []
                if attrs_el:
                    for node in attrs_el.contents:
                        if isinstance(node, Comment):
                            data.append(None)
                        elif isinstance(node, Tag) and node.name == "span":
                            text = node.get_text(strip=True)
                            data.append(text or None)

                image_url = house.find("img").get("data-src")
                datas.append(
                    [
                        section,
                        title,
                        address,
                        community,
                        total_price,
                        parking_note,
                        unit_price,
                        link,
                        image_url,
                    ]
                    + data
                )
                count += 1

            except Exception as e:
                print(f"單筆解析錯誤：{repr(e)}")

        print(f"總筆數 {len(houses)} ／ 取得筆數 {count}")
        return datas

    except Exception as e:
        print(f"頁面抓取錯誤（{url}）：{repr(e)}")
        return []

    finally:
        if chrome:
            chrome.quit()


# 查找最大頁數（維持原本寫法）
def get_max_page(url, timeout=10):
    chrome = None

    try:
        chrome = get_chrome(url)
        print("抓取最大頁數中......")
        WebDriverWait(chrome, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ware-item"))
        )
        soup = BeautifulSoup(chrome.page_source, "lxml")
        pages = int(soup.find("ul", class_="paging").find_all("li")[-1].text.strip())

        return pages

    except Exception as e:
        print(f"抓最大頁數錯誤：{repr(e)}")
        return None

    finally:
        if chrome:
            chrome.quit()


DB_PATH = Path(__file__).resolve().parent.parent / "houses.db"


# 寫入sqlite3
def write_to_db(data):
    columns = [
        "區域",
        "標題",
        "地址",
        "社區",
        "總價",
        "車位說明",
        "單價",
        "連結",
        "圖片",
        "房型",
        "格局",
        "權狀",
        "主建",
        "屋齡",
        "樓層",
    ]
    df = pd.DataFrame(data, columns=columns)

    # 存入 sqlite3
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    try:
        with conn:
            df.to_sql("taoyuan", conn, if_exists="append", index=None)
    finally:
        conn.close()


if __name__ == "__main__":
    url = "https://sale.591.com.tw/?regionid=6&firstRow=0&shType=list"
    pages = get_max_page(url)
    print(f"最大頁數：{pages}頁")

    start = datetime.now()
    print(f"開始時間：{start}")

    # 組合多執行緒的參數
    urls = [
        f"https://sale.591.com.tw/?regionid=6&firstRow={i*30}&shType=list&type=2"
        for i in range(pages)
    ]

    count = 0
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(get_house_page, url) for url in urls]
        for f in futures:
            # result() 會原地等待並取出函式 return 的值
            rows = f.result() or []
            if not rows:
                print("抓取失敗...")
            else:
                write_to_db(rows)
                count += len(rows)

            print(f"目前累計寫入 {count} 筆資料")

    print("==" * 20)
    print(f"共有 {count} 筆資料")

    end = datetime.now()
    print(f"結束時間：{end} => 運行時間：{end - start}")
