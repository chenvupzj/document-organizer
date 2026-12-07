import os
from typing import Annotated, Any
from zipfile import BadZipFile

import mysql.connector
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import BaseModel

# .env 裡的設定載入環境
load_dotenv()


# 使用Pydantic定義匯入資料的格式
class DocumentImportRequest(BaseModel):
    file_name: str
    rows: list[dict[str, Any]]


# 建立 FastAPI 應用程式
app = FastAPI(title="文件整理工具 API")

# FastAPI 加入 CORS 中介層，讓瀏覽器判斷「哪些前端網址可以呼叫這個後端」
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


# /：確認後端有啟動
@app.get("/")
def read_root():
    return {"message": "文件整理工具 API 正常運作"}


# 建立資料庫連線(根據 .env 的設定連接 MySQL)
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


# 測試 MySQL 連線
@app.get("/database/test")
def test_database_connection():
    # 先把兩個變數設成「目前還沒有連線／游標」
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        # cursor：透過這個通道，對 MySQL 下 SQL 指令、讀取結果的工具。
        cursor = connection.cursor()
        # 詢問 MySQL 目前使用哪個資料庫。
        cursor.execute("SELECT DATABASE()")
        # fetchone()讀取資料庫一行
        database_name = cursor.fetchone()[0]

        return {
            "message": "MySQL 連線成功",
            "database": database_name,
        }

    # except 會把錯誤轉成 HTTP 500 回應
    except mysql.connector.Error as error:
        raise HTTPException(
            status_code=500,
            detail=f"MySQL 連線失敗：{error}",
        ) from error

    # finally 會在成功或失敗後關閉 cursor 和資料庫連線。
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# 查詢已儲存的文件資料
@app.get("/documents")
def list_documents():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                id,
                source_file,
                document_no,
                document_name,
                revision,
                check_result,
                imported_at
            FROM documents
            ORDER BY id DESC
        """)
        # 取回所有查詢結果。
        documents = cursor.fetchall()
        # FastAPI 會把 Python 的字典轉成 JSON 回傳給 Vue
        return {
            "count": len(documents),
            "documents": documents,
        }
    except mysql.connector.Error as error:
        raise HTTPException(
            status_code=500,
            detail=f"查詢文件資料失敗：{error}",
        ) from error
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# 清空展示資料(展示用)
@app.delete("/documents")
def clear_documents():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("DELETE FROM documents")
        deleted_count = cursor.rowcount
        connection.commit()

        return {
            "message": "展示資料已清空",
            "deleted_count": deleted_count,
        }

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"清除文件資料失敗：{error}",
        ) from error

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# 上傳並預覽 `.xlsx` 資料(接收 Vue 上傳的 Excel → 讀取和檢查內容 → 把檢查結果回傳給 Vue 預覽。)
@app.post("/documents/preview")
async def preview_documents(file: Annotated[UploadFile, File()]):
    # 檢查檔名是不是以 .xlsx 結尾
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="請上傳 .xlsx 檔案")

    try:
        # 用 openpyxl 開啟 Excel
        workbook = load_workbook(file.file, read_only=True, data_only=True)
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)

        # next() 會從 rows 取出第一列
        header_row = next(rows, None)
        if not header_row:
            raise HTTPException(status_code=400, detail="Excel 工作表沒有資料")

        headers = [
            str(value).strip() if value is not None else "" for value in header_row
        ]
        # 設定這三個欄位是系統要求 Excel 一定要有的
        required_columns = ["文件編號", "文件名稱", "版次"]
        # 逐一檢查必備欄位有沒有出現在 Excel 第一列
        missing_columns = [
            column for column in required_columns if column not in headers
        ]

        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail=f"Excel 缺少必要欄位：{', '.join(missing_columns)}",
            )

        records = []
        # 第一列已經拿來當欄位名稱，因此這個 for 從第二列開始處理資料。
        for row in rows:
            if not any(value is not None and str(value).strip() for value in row):
                continue

            record = {
                headers[index]: row[index] if index < len(row) else None
                for index in range(len(headers))
                if headers[index]
            }
            records.append(record)

        # 建立空集合(用來記住已經看過的「文件編號＋版次」，用來判斷後續資料是否重複。)
        seen_document_revisions = set()

        for record in records:
            issues = []

            missing_fields = [
                column
                for column in required_columns
                if record.get(column) is None or not str(record.get(column)).strip()
            ]

            if missing_fields:
                issues.append(f"缺少：{'、'.join(missing_fields)}")

            document_no = str(record.get("文件編號") or "").strip()
            revision = str(record.get("版次") or "").strip()

            if document_no and revision:
                key = (document_no, revision)

                if key in seen_document_revisions:
                    issues.append("文件編號與版次重複")
                else:
                    seen_document_revisions.add(key)

            record["檢查結果"] = "；".join(issues) if issues else "正常"

        # 把結果回傳給 Vue
        return {
            "file_name": file.filename,
            "sheet_name": sheet.title,
            "columns": [header for header in headers if header] + ["檢查結果"],
            "row_count": len(records),
            "rows": records,
        }

    except HTTPException:
        raise
    except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
        raise HTTPException(
            status_code=400,
            detail="讀取失敗，請確認檔案是有效的 .xlsx 檔案",
        ) from error


# 將預覽資料存入 MySQL
@app.post("/documents/import")
def import_documents(payload: DocumentImportRequest):
    # 如果沒有資料列，程式就回傳錯誤，不繼續寫入
    if not payload.rows:
        raise HTTPException(status_code=400, detail="沒有可儲存的資料")

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # 第一段是 SQL 指令的樣板
        sql = """
            INSERT INTO documents (
                source_file,
                document_no,
                document_name,
                revision,
                check_result
            )
            VALUES (%s, %s, %s, %s, %s)
        """
        # 第二段是要填進樣板的資料。接著用 executemany() 把它們配在一起執行
        values = [
            (
                payload.file_name,  # source_file
                row.get("文件編號"),  # document_no
                row.get("文件名稱"),  # document_name
                row.get("版次"),  # revision
                row.get("檢查結果", "正常"),  # check_result
            )
            for row in payload.rows
        ]

        # executemany()：把多筆資料依照同一個 INSERT 語句寫入。
        cursor.executemany(sql, values)
        # commit()：確認這次資料庫交易，讓新增的資料正式保存。
        connection.commit()

        return {
            "message": "文件資料已儲存",
            "saved_count": cursor.rowcount,
        }
    except mysql.connector.Error as error:
        if connection:
            # 如果資料庫操作失敗，程式會執行rollback()取消尚未成功確認的資料庫變更
            connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"儲存失敗：{error}",
        ) from error
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
