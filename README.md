# 文件整理工具

## 專案簡介

「文件整理工具」是一個工程文件清單管理原型。使用者可以匯入 Excel 文件清單，檢查欄位是否缺漏、文件編號與版次是否重複，並將資料及檢查結果存入 MySQL，供後續查詢。

目前系統處理的是 Excel 中的文件清單資料，例如文件編號、文件名稱與版次；不會儲存原始 Excel 檔案本身。
![Excel 預覽畫面](docs/imges/preview.png)

## 功能

- 上傳 `.xlsx` 檔案並預覽資料
- 檢查是否包含必要欄位：文件編號、文件名稱、版次
- 標示每筆資料缺少的欄位
- 檢查相同文件編號與版次的重複資料
- 搜尋預覽資料及已儲存資料
- 將文件資料、來源檔名與檢查結果存入 MySQL
- 從 MySQL 查回已儲存的文件資料

## 技術

| 部分 | 使用技術 |
| --- | --- |
| 前端 | Vue.js、JavaScript、HTML、CSS、Vite |
| 後端 | Python、FastAPI、openpyxl |
| 資料庫 | MySQL |

## 系統流程

```text
Vue 前端 → FastAPI API → MySQL
```

前端負責選擇 Excel、顯示預覽與搜尋結果。後端負責讀取 Excel、檢查資料並提供 API。MySQL 儲存解析後的文件欄位和檢查結果。


## 系統流程圖

```mermaid
flowchart TD
    A[選擇 Excel 檔案] --> B[Vue 上傳至 FastAPI]
    B --> C[讀取並檢查欄位與資料]
    C --> D[回傳預覽結果]
    D --> E{使用者選擇}
    E -- 儲存 --> F[寫入 MySQL]
    E -- 不儲存 --> G[只查看預覽]
    F --> H[查詢、搜尋與篩選已儲存資料]
    H --> I[Vue 顯示資料表格]
    I --> J[確認清空展示資料]
    J --> K[清除 MySQL 文件資料]

```

## 環境需求

- Node.js 和 npm
- Python 3
- MySQL Server
- MySQL Workbench（用來查看資料庫，可選）

## 初次設定

### 1. 建立 MySQL 資料庫和資料表

在 MySQL Workbench 執行：

```sql
CREATE DATABASE IF NOT EXISTS document_tool
CHARACTER SET utf8mb4;

USE document_tool;

CREATE TABLE IF NOT EXISTS documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    source_file VARCHAR(255) NOT NULL,
    document_no VARCHAR(50),
    document_name VARCHAR(255),
    revision VARCHAR(20),
    check_result VARCHAR(255) NOT NULL,
    imported_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### 2. 設定後端環境變數

在 `backend` 資料夾新增 `.env`，內容如下：

```env
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD="填入你的 MySQL 密碼"
DB_NAME=document_tool
```

請勿將 `.env` 或實際密碼提交到版本控制。確認 `backend/.gitignore` 包含：

```gitignore
.env
.venv/
__pycache__/
```

### 3. 安裝後端套件

在專案根目錄開啟終端機，執行：

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 4. 安裝前端套件

在另一個終端機執行：

```bash
cd frontend
npm install
```

## 本機啟動

啟動前請確認 MySQL Server 正在運作。

### 啟動後端

在後端終端機執行：

```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload --port 8000
```

FastAPI API 文件：<http://127.0.0.1:8000/docs>

### 啟動前端

在另一個終端機執行：

```bash
cd frontend
npm run dev
```

使用 Vite 顯示的網址開啟前端，通常是 <http://localhost:5173>。

前端和後端都要保持執行。停止服務時，可在各自的終端機按 `Control + C`。停止前後端不會刪除 MySQL 中的資料。

## API

| 方法 | 路徑 | 用途 |
| --- | --- | --- |
| `GET` | `/` | 確認後端服務正常 |
| `POST` | `/documents/preview` | 上傳並預覽 `.xlsx` 資料 |
| `POST` | `/documents/import` | 將預覽資料存入 MySQL |
| `GET` | `/documents` | 查詢已儲存的文件資料 |
| `GET` | `/database/test` | 測試 MySQL 連線 |

## 資料表

`documents` 資料表欄位：

| 欄位 | 說明 |
| --- | --- |
| `id` | 資料列的唯一編號 |
| `source_file` | 匯入資料的來源檔名 |
| `document_no` | 文件編號 |
| `document_name` | 文件名稱 |
| `revision` | 文件版次 |
| `check_result` | 資料檢查結果 |
| `imported_at` | 匯入時間 |

缺漏或重複的資料也會保留在資料庫中，並記錄檢查結果，方便後續查看。

## 測試情境

- 正常資料：5 筆完整資料，應全部顯示「正常」
- 混合資料：8 筆資料，包含缺少版次、缺少文件編號及重複的文件編號與版次
- 缺少必要欄位：應收到欄位缺漏的錯誤訊息
- 資料庫讀取：儲存後可從 MySQL 查回文件資料
- 搜尋：輸入文件編號或名稱後，清單應篩選符合資料

## 目前範圍

目前版本處理 `.xlsx` 文件清單資料，使用本機 MySQL。原始 Excel 檔案不會另存到伺服器，也尚未加入 PDF 內容解析、AI 文件分類或 SQL Server 整合。

後續可評估加入 PDF 解析、AI 輔助文件分類，以及部署到公司內網供多人使用。