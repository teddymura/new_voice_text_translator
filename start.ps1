# 音声翻訳アプリ + ngrok 自動起動スクリプト
# 文字化け防止
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "🎙️ 音声翻訳アプリ + ngrok 起動中..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Whisperを有効化
$env:USE_WHISPER = "true"

# Flaskアプリを別ウィンドウで起動
Write-Host "✅ Flaskアプリを起動しています..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:USE_WHISPER='true'; python app.py"

# アプリの起動を待つ
Write-Host "⏳ アプリの起動を待っています（8秒）..." -ForegroundColor Yellow
Start-Sleep -Seconds 8

# ローカルでアクセス可能か確認
try {
    $response = Invoke-WebRequest -Uri "http://localhost:5000" -UseBasicParsing -TimeoutSec 5
    Write-Host "✅ Flaskアプリが正常に起動しました" -ForegroundColor Green
} catch {
    Write-Host "⚠️ 警告: Flaskアプリの起動確認に失敗しました" -ForegroundColor Red
    Write-Host "   そのまま続行します..." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "🌐 ngrokトンネルを開いています..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📱 表示されるURLをスマホのブラウザで開いてください" -ForegroundColor Yellow
Write-Host ""

# ngrokを起動（このウィンドウに表示される）
ngrok http 5000

# 終了メッセージ
Write-Host ""
Write-Host "========================================" -ForegroundColor Gray
Write-Host "✅ ngrokを終了しました" -ForegroundColor Gray
Write-Host "   ※ Flaskアプリは別ウィンドウで実行中です" -ForegroundColor Yellow
Write-Host "   ※ そちらのウィンドウでCtrl+Cを押して終了してください" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Gray
Write-Host ""
Read-Host "Enterキーで閉じる"