# 桃園 591 買房／賣房查詢與行情視覺化系統

使用 Python + Tkinter 打造的單機桌面應用程式，結合 SQLite 資料庫與自繪互動圖表，提供桃園地區 591 售屋物件的多條件查詢、賣房行情估價、數據視覺化與收藏比較功能。

## 專案結構

```text
591-app/
├── app.py                        # Tkinter 桌面主程式（買房查詢／賣房估價／視覺化／收藏）
├── db_manager.py                 # SQLite 資料清洗、去重與查詢層（HouseDB）
├── charts.py                     # Tkinter Canvas 互動式圖表元件
├── houses.db                     # SQLite 資料庫（透過 Git LFS 管理）
├── docs/
│   └── screenshots/              # README 介面預覽截圖
├── crawler/
│   ├── get_house_thread_v4.py    # 591 桃園售屋多執行緒爬蟲（寫入根目錄 houses.db）
│   └── tools.py                  # Selenium / requests 工具函式
├── requirements.txt              # 相依套件清單
├── .gitattributes                # Git LFS 設定
└── .gitignore                    # Git 忽略清單
```

## 環境需求與安裝

本專案使用 Python 3（需內建 `tkinter` 與 `sqlite3`）。安裝相依套件：

```powershell
pip install -r requirements.txt
```

> 若使用 Git clone 取得專案，請先確認已安裝 [Git LFS](https://git-lfs.com/)，以下載完整的 `houses.db`：
> ```powershell
> git lfs install
> git lfs pull
> ```

## 使用方式

### 啟動查詢系統

```powershell
python app.py
```

### 更新售屋資料（選用）

爬蟲會將抓取結果寫入專案根目錄的 `houses.db` 之 `taoyuan` 資料表（主程式會自動或透過底部「重整清洗資料」建立去重與數值化後的 `taoyuan_clean` 表）：

```powershell
cd crawler
python get_house_thread_v4.py
```

## 介面預覽

### 買房查詢
![買房查詢](docs/screenshots/buy.png)

### 賣房估價
![賣房估價](docs/screenshots/sell.png)

### 數據視覺化
![數據視覺化](docs/screenshots/viz.png)

### 收藏比較
![收藏比較](docs/screenshots/fav.png)

## 功能簡介

- **買房查詢**：支援關鍵字、行政區、房型、格局、總價／單價／坪數區間、屋齡上限與含車位篩選；提供 KPI 統計卡、可排序與分頁表格、物件縮圖預覽、開啟 591 連結、加入收藏與複製摘要。
- **賣房估價**：依區域與條件比對相似在售物件，計算 P25–P75 單價區間、中位數單價與預估總價區間，並顯示單價分佈條與可排序競品表。
- **數據視覺化**：可依行政區篩選與切換「平均單價／物件數量」，包含各區橫條圖、總價分佈直條圖、房型甜甜圈圖與屋齡 vs 單價散佈圖。
- **收藏比較**：管理收藏物件並支援匯出 UTF-8-SIG CSV。
