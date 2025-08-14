
import os
import json
from azure.ai.inference import ChatCompletionsClient
from azure.ai.inference.models import SystemMessage, UserMessage
from azure.core.credentials import AzureKeyCredential
from ecdsa.util import encoded_oid_ecPublicKey
from fastapi import  FastAPI, Depends,APIRouter,Response
from sqlalchemy.orm import Session
from models.models import ChatHistory, SystemMetrics
from database.database import get_db
from fastapi import WebSocket, WebSocketDisconnect
import sounddevice as sd
import base64
import io
import uuid
import requests
from pydub import AudioSegment
from fastapi import UploadFile
from pydub.utils import which

app = FastAPI()
router = APIRouter()
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import JSONResponse
import httpx
import json
import os
import traceback
AZURE_API_KEY = os.getenv("AZURE_SPEECH_KEY")

AZURE_VERSION = os.getenv("AZURE_VERSION")
AZURE_ENDPOINT = os.getenv("AZURE_ENDPOINT")

# Azure setup
client = ChatCompletionsClient(
    endpoint=AZURE_ENDPOINT,
    credential=AzureKeyCredential(os.getenv("AZURE_SPEECH_KEY")),
    api_version=AZURE_VERSION
)
#for local window's setup
'''Full paths to ffmpeg and ffprobe
#ffmpeg_path = r"C:\ffmpeg\ffmpeg-7.1.1-essentials_build\bin\ffmpeg.exe"


# Explicitly set all 3 hooks
#AudioSegment.ffmpeg = ffmpeg_path

# import os
# print("FFmpeg path exists:", os.path.exists(AudioSegment.converter))'''



async def convert_webm_to_mp3(webm_file: UploadFile) -> bytes:
    #  print("✅ Using ffmpeg:", AudioSegment.ffmpeg)
    # os.environ["PATH"] += os.pathsep + os.path.dirname(ffmpeg_path)
    # os.environ["FFMPEG_BINARY"] = ffmpeg_path
    data = await webm_file.read()

    # Convert webm to mp3
    audio = AudioSegment.from_file(io.BytesIO(data), format="webm")
    mp3_buffer = io.BytesIO()
    audio.export(mp3_buffer, format="mp3")

    return mp3_buffer.getvalue()


@router.post("/microphone")
def check_microphone():
    try:
        devices = sd.query_devices()
        input_devices = [dev for dev in devices if dev['max_input_channels'] > 0]
        if input_devices:
            return {"microphone_accessible": True, "input_devices": input_devices}
        else:
            return JSONResponse(
                status_code=404,
                content={"microphone_accessible": False, "message": "No input device found."}
            )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"microphone_accessible": False, "error": str(e)}
        )

AZURE_API_KEY = os.getenv("AZURE_SPEECH_KEY")
AZURE_SPEECH_ENDPOINT = os.getenv("AZURE_SPEECH_ENDPOINT")
app = FastAPI()

@router.post("/STT")
async def transcribe_audio(
    audio: UploadFile = File(...),
    locales: str = Form("en-US"),
    profanityFilterMode: str = Form("Masked"),
    channels: str = Form("0,1")  # comma-separated string
):
    try:
        # Prepare JSON definition payload
        definition = {
            "locales": locales.split(","),
            "profanityFilterMode": profanityFilterMode,
            "channels": list(map(int, channels.split(",")))
        }

        # Prepare multipart form data
        try:
            mp3_bytes = await convert_webm_to_mp3(audio)
            files = {
                "audio": (audio.filename.replace('.webm', '.mp3'), mp3_bytes, "audio/mpeg"),
                "definition": (None, json.dumps(definition), "application/json")
            }
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": f"Failed to convert audio or prepare files: {str(e)}"})

        headers = {
            "Ocp-Apim-Subscription-Key": AZURE_API_KEY,
            "Accept": "application/json"
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                AZURE_SPEECH_ENDPOINT,
                headers=headers,
                files=files
            )
        azure_result = response.json()

        # Option 1: Return text per channel
        simple_output = {
            f"channel_{p['channel']}": p['text']
            for p in azure_result.get("combinedPhrases", [])
        }

        return JSONResponse(status_code=200, content=simple_output)

    except Exception as e:
        raise e
        return JSONResponse(status_code=500, content={"error": str(e)})
    

# Replace with your Azure Speech Service Key and Region
AZURE_SPEECH_KEY = os.getenv("AZURE_SPEECH_KEY")
AZURE_SERVICE_REGION = "eastus2"
VOICE_NAME = "en-US-EmmaNeural"

def synthesize_text_to_base64(text: str, voice: str = "en-US-EmmaNeural") -> str:
    """
    Uses Azure Speech REST API to synthesize speech from text and return base64-encoded MP3.
    """
    # Step 1: Get access token
    token_url = f"https://{AZURE_SERVICE_REGION}.api.cognitive.microsoft.com/sts/v1.0/issueToken"
    token_headers = {
        "Ocp-Apim-Subscription-Key": AZURE_SPEECH_KEY
    }
    token_response = requests.post(token_url, headers=token_headers)
    if token_response.status_code != 200:
        raise Exception(f"Failed to get access token: {token_response.text}")

    access_token = token_response.text

    # Step 2: Build SSML payload
    ssml = f"""
    <speak version='1.0' xml:lang='en-US'>
        <voice xml:lang='en-US' name='{voice}'>
            {text}
        </voice>
    </speak>
    """

    # Step 3: Send TTS request
    tts_url = f"https://{AZURE_SERVICE_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
    tts_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "audio-16khz-128kbitrate-mono-mp3",
        "User-Agent": "azure-tts-rest-api"
    }

    tts_response = requests.post(tts_url, headers=tts_headers, data=ssml.encode("utf-8"))
    if tts_response.status_code != 200:
        raise Exception(f"TTS synthesis failed: {tts_response.status_code} - {tts_response.text}")

    # Step 4: Convert to base64
    return base64.b64encode(tts_response.content).decode("utf-8")




from typing import List, Dict

@router.get("/chat/{user_id}/{agent_id}", response_model=List[Dict[str, str]])
def get_chat_history(user_id: int, agent_id: str, db: Session = Depends(get_db)):
    print(f"From frontend: user_id={user_id!r} ({type(user_id)}), agent_id={agent_id!r} ({type(agent_id)})")
    chat = db.query(ChatHistory).filter_by(user_id=user_id, agent_id=agent_id).first()
    print(f"🔍 Found chat: {chat}")
    if not chat:
        all_chats = db.query(ChatHistory).all()
        print("📋 Existing chats in DB:")
        for c in all_chats:
            print(f"user_id={c.user_id}, agent_id={c.agent_id}")
        return []  # ✅ Return empty list if no chat found
    return chat.messages
