<script setup>
import { computed, ref } from "vue";

// 儲存畫面狀態
const selectedFile = ref(null);
const previewResult = ref(null);
const searchKeyword = ref("");
const savedDocuments = ref([]);
const savedSearchKeyword = ref("");

// 篩選已儲存的文件
const savedStatusFilter = ref("all");
const filteredSavedDocuments = computed(() => {
  const keyword = savedSearchKeyword.value.trim().toLowerCase();

  return savedDocuments.value.filter((document) => {
    const documentNo = String(document.document_no ?? "").toLowerCase();
    const documentName = String(document.document_name ?? "").toLowerCase();

    const matchesKeyword =
      !keyword || documentNo.includes(keyword) || documentName.includes(keyword);

    const matchesStatus =
      savedStatusFilter.value === "all" ||
      (savedStatusFilter.value === "normal" && document.check_result === "正常") ||
      (savedStatusFilter.value === "issue" && document.check_result !== "正常");

    return matchesKeyword && matchesStatus;
  });
});
const isLoadingSaved = ref(false); // 是否正在載入資料
const hasLoadedSavedDocuments = ref(false); // 是否曾載入資料
const savedError = ref(""); //載入資料時的錯誤訊息

// 篩選 Excel 預覽資料
const previewStatusFilter = ref("all");
const filteredRows = computed(() => {
  if (!previewResult.value) return [];

  const keyword = searchKeyword.value.trim().toLowerCase();

  return previewResult.value.rows.filter((row) => {
    const documentNo = String(row["文件編號"] ?? "").toLowerCase();
    const documentName = String(row["文件名稱"] ?? "").toLowerCase();

    const matchesKeyword =
      !keyword || documentNo.includes(keyword) || documentName.includes(keyword);

    const matchesStatus =
      previewStatusFilter.value === "all" ||
      (previewStatusFilter.value === "normal" && row["檢查結果"] === "正常") ||
      (previewStatusFilter.value === "issue" && row["檢查結果"] !== "正常");

    return matchesKeyword && matchesStatus;
  });
});

// 管理訊息和操作狀態
const errorMessage = ref("");
const isUploading = ref(false);
const isSaving = ref(false);
const isSaved = ref(false);
const saveMessage = ref("");
const saveError = ref("");

// 清空展示資料狀態
const isClearingSaved = ref(false);
const clearSavedMessage = ref("");
const clearSavedError = ref("");
const fileInput = ref(null);

// 使用者選擇檔案時
function handleFileChange(event) {
  const file = event.target.files[0];
  selectedFile.value = file || null;
  previewResult.value = null;
  errorMessage.value = "";
  isSaved.value = false;
  saveMessage.value = "";
  saveError.value = "";
}

// 上傳並取得預覽結果
async function uploadAndPreview() {
  if (!selectedFile.value) return;

  // 把選好的檔案放進 FormData，
  const formData = new FormData();
  formData.append("file", selectedFile.value);

  previewResult.value = null;
  errorMessage.value = "";
  isUploading.value = true;

  // 再用 POST 傳到本機後端的 /documents/preview
  try {
    const response = await fetch("http://127.0.0.1:8000/documents/preview", {
      method: "POST",
      body: formData,
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "檔案處理失敗");
    }

    previewResult.value = result;
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : "上傳時發生錯誤";
  } finally {
    isUploading.value = false;
    isSaved.value = false;
    saveMessage.value = "";
    saveError.value = "";
  }
}

// 將預覽資料儲存到資料庫
async function saveToDatabase() {
  if (!previewResult.value || isSaved.value) return;

  isSaving.value = true;
  saveMessage.value = "";
  saveError.value = "";

  try {
    const response = await fetch("http://127.0.0.1:8000/documents/import", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        file_name: previewResult.value.file_name,
        rows: previewResult.value.rows,
      }),
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "儲存失敗");
    }

    saveMessage.value = `成功儲存 ${result.saved_count} 筆資料`;
    isSaved.value = true;
  } catch (error) {
    saveError.value = error instanceof Error ? error.message : "儲存時發生錯誤";
  } finally {
    isSaving.value = false;
  }
}

// 從資料庫載入文件
async function loadSavedDocuments() {
  isLoadingSaved.value = true;
  savedError.value = "";

  try {
    const response = await fetch("http://127.0.0.1:8000/documents");
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "讀取資料失敗");
    }

    savedDocuments.value = result.documents;
    hasLoadedSavedDocuments.value = true;
  } catch (error) {
    savedError.value = error instanceof Error ? error.message : "讀取資料時發生錯誤";
  } finally {
    isLoadingSaved.value = false;
  }
}

// 清空資料庫中的所有文件資料
async function clearSavedDocuments() {
  const confirmed = window.confirm("確定清空資料庫中的所有文件資料？此操作無法復原。");

  if (!confirmed) return;

  isClearingSaved.value = true;
  clearSavedMessage.value = "";
  clearSavedError.value = "";

  try {
    const response = await fetch("http://127.0.0.1:8000/documents", {
      method: "DELETE",
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "清空資料失敗");
    }

    savedDocuments.value = [];
    savedSearchKeyword.value = "";
    hasLoadedSavedDocuments.value = false;
    selectedFile.value = null;
    previewResult.value = null;
    searchKeyword.value = "";
    isSaved.value = false;
    saveMessage.value = "";
    saveError.value = "";

    if (fileInput.value) {
      fileInput.value.value = "";
    }

    clearSavedMessage.value = `已清空 ${result.deleted_count} 筆資料`;
  } catch (error) {
    clearSavedError.value = error instanceof Error ? error.message : "清空資料時發生錯誤";
  } finally {
    isClearingSaved.value = false;
  }
}
</script>

<template>
  <main class="page">
    <header class="page-header">
      <p class="eyebrow">DOCUMENT TOOL</p>
      <h1>文件整理工具</h1>
      <p class="description">匯入工程文件清單，整理文件編號、名稱與版次。</p>
    </header>

    <section class="panel">
      <h2>匯入文件清單</h2>
      <p class="hint">選擇 Excel 檔案，檢查文件資料是否完整或重複。</p>

      <label class="file-picker">
        <span>選擇 Excel 檔案</span>
        <input ref="fileInput" type="file" accept=".xlsx,.xls" @change="handleFileChange" />
      </label>

      <p class="file-note">支援 .xlsx、.xls 格式</p>
      <p v-if="selectedFile">已選擇：{{ selectedFile.name }}</p>

      <button
        type="button"
        :disabled="!selectedFile || isUploading || previewResult"
        @click="uploadAndPreview"
      >
        {{ isUploading ? "上傳中..." : previewResult ? "已完成預覽" : "上傳並預覽" }}
      </button>

      <button
        v-if="previewResult"
        type="button"
        :disabled="isSaving || isSaved"
        @click="saveToDatabase"
      >
        {{ isSaving ? "儲存中..." : isSaved ? "已儲存" : "儲存至資料庫" }}
      </button>

      <p v-if="saveMessage">{{ saveMessage }}</p>
      <p v-if="saveError">{{ saveError }}</p>

      <p v-if="errorMessage">{{ errorMessage }}</p>
      <p v-if="previewResult">共 {{ previewResult.row_count }} 筆資料</p>

      <input
        v-if="previewResult"
        v-model="searchKeyword"
        type="search"
        placeholder="搜尋文件編號或名稱"
      />

      <select v-if="previewResult" v-model="previewStatusFilter">
        <option value="all">全部狀態</option>
        <option value="normal">正常</option>
        <option value="issue">異常</option>
      </select>

      <p v-if="previewResult">
        顯示 {{ filteredRows.length }} / {{ previewResult.row_count }} 筆資料
      </p>

      <p v-if="savedDocuments.length && filteredSavedDocuments.length === 0">找不到符合的資料。</p>
      <table v-if="previewResult">
        <thead>
          <tr>
            <th v-for="column in previewResult.columns" :key="column">
              {{ column }}
            </th>
          </tr>
        </thead>

        <tbody>
          <tr v-for="(row, index) in filteredRows" :key="index">
            <td
              v-for="column in previewResult.columns"
              :key="column"
              :class="{
                'cell-error': column === '檢查結果' && row[column] !== '正常',
                'cell-normal': column === '檢查結果' && row[column] === '正常',
              }"
            >
              {{ row[column] ?? "—" }}
            </td>
          </tr>
        </tbody>
      </table>

      <button type="button" :disabled="isLoadingSaved" @click="loadSavedDocuments">
        {{ isLoadingSaved ? "讀取中..." : "從資料庫載入資料" }}
      </button>

      <button
        type="button"
        :disabled="isClearingSaved || isSaving || isUploading"
        @click="clearSavedDocuments"
      >
        {{ isClearingSaved ? "清除中..." : "清空展示資料" }}
      </button>

      <p v-if="clearSavedMessage">{{ clearSavedMessage }}</p>
      <p v-if="clearSavedError">{{ clearSavedError }}</p>

      <p v-if="savedError">{{ savedError }}</p>

      <section v-if="hasLoadedSavedDocuments">
        <h2>已儲存的文件</h2>
        <p v-if="savedDocuments.length">共 {{ savedDocuments.length }} 筆資料</p>
        <p v-else>目前沒有已儲存的資料。</p>

        <input
          v-if="savedDocuments.length"
          v-model="savedSearchKeyword"
          type="search"
          placeholder="搜尋已儲存的文件編號或名稱"
        />

        <select v-if="savedDocuments.length" v-model="savedStatusFilter">
          <option value="all">全部狀態</option>
          <option value="normal">正常</option>
          <option value="issue">異常</option>
        </select>

        <p v-if="savedDocuments.length">
          顯示 {{ filteredSavedDocuments.length }} / {{ savedDocuments.length }} 筆資料
        </p>

        <p v-if="savedDocuments.length && filteredSavedDocuments.length === 0">
          找不到符合的資料。
        </p>

        <table v-if="savedDocuments.length">
          <thead>
            <tr>
              <th>文件編號</th>
              <th>文件名稱</th>
              <th>版次</th>
              <th>檢查結果</th>
              <th>來源檔案</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="document in filteredSavedDocuments" :key="document.id">
              <td>{{ document.document_no ?? "—" }}</td>
              <td>{{ document.document_name ?? "—" }}</td>
              <td>{{ document.revision ?? "—" }}</td>
              <td :class="document.check_result === '正常' ? 'cell-normal' : 'cell-error'">
                {{ document.check_result }}
              </td>
              <td>{{ document.source_file }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </section>
  </main>
</template>

<style>
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family: Arial, "Noto Sans TC", sans-serif;
  color: #243247;
  background: #f4f6f9;
}

.page {
  width: min(900px, calc(100% - 40px));
  margin: 72px auto;
}

.page-header {
  margin-bottom: 32px;
}

.eyebrow {
  margin: 0 0 10px;
  color: #54749b;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 1.5px;
}

h1 {
  margin: 0;
  font-size: 32px;
  color: #54749b;
}

.description {
  margin-top: 12px;
  color: #68778a;
}

.panel {
  padding: 28px;
  border: 1px solid #a8b0d3;
  border-radius: 12px;
  background: white;
}

h2 {
  margin: 0;
  font-size: 20px;
  color: #254a72;
}

.hint,
.file-note {
  color: #68778a;
}

.file-picker {
  display: inline-flex;
  margin-top: 16px;
  padding: 11px 18px;
  border-radius: 8px;
  color: white;
  background: #315f91;
  cursor: pointer;
}

.file-picker input {
  display: none;
}

.file-note {
  margin-bottom: 0;
  font-size: 13px;
}

.cell-error {
  color: #b42318;
  font-weight: 700;
}

.cell-normal {
  color: #15803d;
  font-weight: 700;
}

button {
  margin: 8px 8px 0 0;
  padding: 10px 16px;
  border: 0;
  border-radius: 8px;
  color: white;
  background: #315f91;
  font: inherit;
  cursor: pointer;
}

button:hover:not(:disabled) {
  background: #254a72;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

input[type="search"] {
  width: min(100%, 380px);
  margin: 12px 0;
  padding: 10px 12px;
  border: 1px solid #ccd5df;
  border-radius: 8px;
  font: inherit;
}

table {
  width: 100%;
  margin-top: 16px;
  border-collapse: collapse;
  font-size: 15px;
}

th,
td {
  padding: 12px;
  border-bottom: 1px solid #e2e7ee;
  text-align: left;
}

th {
  background: #f4f6f9;
  font-weight: 700;
}

tr:hover td {
  background: #fafbfd;
}
</style>
