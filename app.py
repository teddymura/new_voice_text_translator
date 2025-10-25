from flask import Flask, request, jsonify, render_template
from googletrans import Translator
import os
import uuid
import glob
import logging

# ロギング設定
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Whisper の利用可否を環境変数で制御
USE_WHISPER = os.getenv("USE_WHISPER", "false").lower() == "true"
if USE_WHISPER:
    try:
        import whisper
        model = whisper.load_model("base")
        logger.info("✅ Whisper モデルを読み込みました")
    except Exception as e:
        logger.error(f"Whisper の読み込みに失敗: {e}")
        model = None
        USE_WHISPER = False
else:
    model = None

app = Flask(__name__)
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs("static", exist_ok=True)

translator = Translator()

# TTS プロバイダーの優先順位
TTS_PROVIDERS = []

# 1. gTTS を試す
try:
    from gtts import gTTS
    TTS_PROVIDERS.append("gtts")
    logger.info("✅ gTTS は利用可能です")
except ImportError:
    logger.warning("⚠️ gTTS がインストールされていません")

# 2. pyttsx3 を試す（完全オフライン）
try:
    import pyttsx3
    TTS_PROVIDERS.append("pyttsx3")
    logger.info("✅ pyttsx3 は利用可能です")
except ImportError:
    logger.warning("⚠️ pyttsx3 がインストールされていません")

# 3. edge-tts を試す
try:
    import edge_tts
    import asyncio
    TTS_PROVIDERS.append("edge_tts")
    logger.info("✅ edge-tts は利用可能です")
except ImportError:
    logger.warning("⚠️ edge-tts がインストールされていません")

logger.info(f"📋 利用可能なTTSプロバイダー: {TTS_PROVIDERS}")


def generate_tts_gtts(text, lang, output_path):
    """gTTS で音声生成"""
    try:
        tts = gTTS(text, lang=lang)
        tts.save(output_path)
        return True
    except Exception as e:
        logger.error(f"gTTS エラー: {e}")
        return False


def generate_tts_pyttsx3(text, lang, output_path):
    """pyttsx3 で音声生成（オフライン）"""
    try:
        engine = pyttsx3.init()
        voices = engine.getProperty('voices')
        if lang == 'ja':
            for voice in voices:
                if 'japanese' in voice.name.lower() or 'ja' in voice.id.lower():
                    engine.setProperty('voice', voice.id)
                    break
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        return True
    except Exception as e:
        logger.error(f"pyttsx3 エラー: {e}")
        return False


async def generate_tts_edge_async(text, lang, output_path):
    """edge-tts で音声生成（非同期）"""
    try:
        voice_map = {
            'ja': 'ja-JP-NanamiNeural',
            'en': 'en-US-JennyNeural',
            'zh-cn': 'zh-CN-XiaoxiaoNeural',
            'zh-tw': 'zh-TW-HsiaoChenNeural',
            'ko': 'ko-KR-SunHiNeural',
            'es': 'es-ES-ElviraNeural',
            'fr': 'fr-FR-DeniseNeural',
            'de': 'de-DE-KatjaNeural',
            'it': 'it-IT-ElsaNeural',
            'vi': 'vi-VN-HoaiMyNeural',
            'pt': 'pt-PT-RaquelNeural',
            'ru': 'ru-RU-SvetlanaNeural',
            'id': 'id-ID-GadisNeural',
            'tl': 'fil-PH-BlessicaNeural',
            'hi': 'hi-IN-SwaraNeural',
            'my': 'my-MM-NilarNeural',
            'ne': 'ne-NP-HemkalaNeural',
        }
        voice = voice_map.get(lang, 'en-US-JennyNeural')
        
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(output_path)
        return True
    except Exception as e:
        logger.error(f"edge-tts エラー: {e}")
        return False


def generate_tts_edge(text, lang, output_path):
    """edge-tts の同期ラッパー"""
    try:
        asyncio.run(generate_tts_edge_async(text, lang, output_path))
        return True
    except Exception as e:
        logger.error(f"edge-tts 実行エラー: {e}")
        return False


def generate_tts(text, lang, output_path):
    """利用可能なTTSプロバイダーを順に試す"""
    for provider in TTS_PROVIDERS:
        logger.info(f"🔄 {provider} で音声生成を試みます...")
        
        try:
            if provider == "gtts":
                if generate_tts_gtts(text, lang, output_path):
                    logger.info(f"✅ {provider} で音声生成成功")
                    return True
                    
            elif provider == "pyttsx3":
                if generate_tts_pyttsx3(text, lang, output_path):
                    logger.info(f"✅ {provider} で音声生成成功")
                    return True
                    
            elif provider == "edge_tts":
                if generate_tts_edge(text, lang, output_path):
                    logger.info(f"✅ {provider} で音声生成成功")
                    return True
                    
        except Exception as e:
            logger.error(f"{provider} で予期しないエラー: {e}")
            continue
    
    logger.error("❌ すべてのTTSプロバイダーが失敗しました")
    return False


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/translate_tts", methods=["POST"])
def translate_tts():
    try:
        audio = request.files.get("audio")
        text_input = request.form.get("text", "").strip()
        target_lang = request.form.get("target_lang", "ja")

        recognized_text = ""

        # 優先順位: テキスト入力 > 音声ファイル
        if text_input:
            recognized_text = text_input
            logger.info(f"📝 テキスト入力: {recognized_text}")
        elif USE_WHISPER and audio:
            filename = f"{uuid.uuid4()}.wav"
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            audio.save(filepath)
            try:
                logger.info("🎤 Whisperで音声認識中...")
                result = model.transcribe(filepath)
                recognized_text = result["text"]
                logger.info(f"✅ 認識結果: {recognized_text}")
            finally:
                if os.path.exists(filepath):
                    os.remove(filepath)
        elif audio:
            return jsonify({
                "error": "Whisperが有効化されていません。テキスト入力を使用してください。"
            }), 400

        if not recognized_text:
            return jsonify({"error": "テキストまたは音声を入力してください"}), 400

        # 翻訳
        logger.info(f"🌐 翻訳中: '{recognized_text}' -> {target_lang}")
        translated = translator.translate(recognized_text, dest=target_lang)
        translated_text = translated.text
        logger.info(f"✅ 翻訳結果: {translated_text}")

        # 音声生成
        tts_filename = f"{uuid.uuid4()}.mp3"
        tts_path = os.path.join("static", tts_filename)
        
        if not generate_tts(translated_text, target_lang, tts_path):
            return jsonify({
                "error": "音声生成に失敗しました。TTSプロバイダーが利用できません。",
                "recognized_text": recognized_text,
                "translated_text": translated_text
            }), 500

        # 古いmp3を整理（最新3つだけ残す）
        mp3_files = sorted(glob.glob("static/*.mp3"), key=os.path.getmtime, reverse=True)
        for old_file in mp3_files[3:]:
            try:
                os.remove(old_file)
                logger.info(f"🗑️ 古い音声ファイルを削除: {old_file}")
            except Exception as e:
                logger.warning(f"⚠️ ファイル削除失敗: {old_file} - {e}")

        return jsonify({
            "recognized_text": recognized_text,
            "translated_text": translated_text,
            "audio_file": "/" + tts_path.replace("\\", "/")
        })

    except Exception as e:
        logger.error(f"❌ エラー発生: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.errorhandler(Exception)
def handle_error(e):
    logger.error(f"❌ 予期しないエラー: {e}", exc_info=True)
    return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🎙️  音声翻訳アプリを起動しています...")
    print("="*60)
    
    if not TTS_PROVIDERS:
        print("⚠️  警告: TTSプロバイダーが1つも利用できません！")
        print("\n以下のいずれかをインストールしてください:")
        print("  pip install gtts")
        print("  pip install pyttsx3")
        print("  pip install edge-tts")
    else:
        print(f"✅ 利用可能なTTSプロバイダー: {', '.join(TTS_PROVIDERS)}")
    
    if USE_WHISPER and model:
        print("✅ Whisper音声認識が有効です")
    else:
        print("ℹ️  Whisperは無効です（テキスト入力のみ利用可能）")
    
    print("\n🌐 アプリURL: http://localhost:5000")
    print("="*60 + "\n")
    
    app.run(debug=True, host="0.0.0.0", port=5000)