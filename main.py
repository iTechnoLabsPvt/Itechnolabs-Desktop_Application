from fileinput import filename

from anyio import sleep
from fastapi import FastAPI, Request,HTTPException, logger# type: ignore
from fastapi.middleware.cors import CORSMiddleware# type: ignore
from pydantic import BaseModel# type: ignore
from typing import Dict, Optional
from routes import auth, chatbot, metrices,l34h
from database.database import initialize_db
from routes.metrices import get_current_user, get_user_from_token
import re
import os
import uuid
import asyncio
from starlette.middleware.sessions import SessionMiddleware
import os
from fastapi.staticfiles import StaticFiles
import json
import base64
import httpx
import asyncio
from fastapi import WebSocket, WebSocketDisconnect, Depends
from routes.l34h import synthesize_text_to_base64
initialize_db()  # Creates tables if they don't exist
app = FastAPI(
    title="FastAPI App", 
    description="FastAPI-based Backend API communicating with DynamoDB",
    version="0.115.11"
)


#CORS for Electron frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:1212")],  # Electron dev origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

#Include routes
app.include_router(auth.router, prefix="/api", tags=["auth"])
app.include_router(metrices.router, prefix="/api", tags=["metrices"])
app.include_router(chatbot.router, prefix="/api", tags=["chats"])
app.include_router(l34h.router, prefix="/api", tags=["L24H"])
app.mount("/static", StaticFiles(directory=os.path.join(os.getcwd(), "static")), name="static")


############################   websocket connection   ################################

import json
from azure.ai.inference.models import SystemMessage
from fastapi import  FastAPI, Depends
from sqlalchemy.orm import Session
from models.models import ChatHistory, SystemMetrics, User
from database.database import get_db
from fastapi import WebSocket, WebSocketDisconnect
from openai import AzureOpenAI


# Azure setup
endpoint = os.getenv("AZURE_AI_ENDPOINT")
# System prompt for chatbot
system_message = SystemMessage(content="""
You are L34H, a friendly and professional assistant who helps people fix common computer issues.

The user may not be tech-savvy, so explain things in simple, helpful language.
DO NOT use emojis in your responses.
You have access to these tools:
- detect high memory usage
- detect high CPU usage
- clean up temporary files
- detect idle or unresponsive processes
- monitor network usage
- close Chrome tabs
Based on the system info and what the user is experiencing, kindly suggest which of the above tools could help and briefly explain why—using plain English.

End your message with:
"Would you like me to run any of these tools for you? Just let me know the names."

Do not include your internal reasoning or technical jargon—keep it clear and friendly.
""")

# Dummy remediation functions
def detect_high_memory_usage():
    print("✅ Executing: detect_high_memory_usage() - Memory optimization done.")

def detect_high_cpu_usage():
    print("✅ Executing: detect_high_cpu_usage() - CPU-intensive processes handled.")

def cleanup_temp_files():
    print("✅ Executing: cleanup_temp_files() - Temporary files cleaned.")

def detect_idle_processes():
    print("✅ Executing: detect_idle_processes() - Idle processes checked.")

def close_chrome_tabs():
    print("✅ Executing: close_chrome_tabs() - Idle processes checked.")

def monitor_network_usage():
    print("✅ Executing: monitor_network_usage() - Network traffic optimized.")

# Helper function to fetch system info
def get_system_info_by_token(agent_id: str, db: Session):
    return db.query(SystemMetrics).filter(agent_id == SystemMetrics.agent_id).first()
def get_agent_id_by_user_id(user_id: int, db: Session):
    user = user_id

    result = db.query(SystemMetrics.agent_id).filter(SystemMetrics.user_id == user).first()
    if result:
        return result.agent_id
    return None


AZURE_API_KEY = os.getenv("AZURE_SPEECH_KEY")
AZURE_VERSION = os.getenv("AZURE_VERSION")
AZURE_ENDPOINT = os.getenv("AZURE_ENDPOINT")
# Azure OpenAI client
client = AzureOpenAI(
    api_version=AZURE_VERSION,
    azure_endpoint=AZURE_ENDPOINT,
    api_key=AZURE_API_KEY
)

 # Adjust if different

def save_chat_message(db: Session, user_id: int, agent_id: str, sender: str, message: str):
    print(f"Saving message from {sender} for user {user_id} and agent {agent_id}: {message}")
    chat = db.query(ChatHistory).filter_by(user_id=user_id, agent_id=agent_id).first()

    new_msg = {"sender": sender, "message": message}

    if chat:
        chat.messages.append(new_msg)
        db.commit()
    else:
        chat = ChatHistory(
            user_id=user_id,
            agent_id=agent_id,
            messages=[new_msg]
        )
        db.add(chat)
        db.commit()
async def send_text_or_audio(websocket, text: str, audio_reply: bool, label: str = "response"):
    if audio_reply:
        try:
            audio_url = "/static/audio/analysing_0c04d35091224a3690bae662386d1866.mp3"
            await websocket.send_text(json.dumps({"audio_url": audio_url}))
        except Exception as e:
            await websocket.send_text(f"⚠️ Audio synthesis failed: {str(e)}")
    else:
        await websocket.send_text(text)

from websocket_manager import manager
@app.websocket("/ws/chatbot")
async def chatbot_ws(websocket: WebSocket, db: Session = Depends(get_db)):
    token = websocket.cookies.get("access_token")
    if not token:
        await websocket.close(code=1008)
        return

    try:
        user_id = get_user_from_token(token, db)
        print(f"WebSocket connection established for user ID: {user_id.id}")
    except Exception:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    await manager.connect(websocket, user_id.id)
    

    await sleep(2)  # Let connection stabilize
    await websocket.send_text("**👋 Hi, I'm L34H, your system assistant.** \n How can I help you today?")

    try:
        while True:
            raw_data = await websocket.receive_text()
            print(f"Received raw data data: {raw_data}")
            message = json.loads(raw_data)

            user_msg = message.get("message", "").strip()
            audio_input = message.get("audio")
            audio_reply = message.get("audio_reply", False)

            if user_id is None:
                if not token:
                    await websocket.send_text("⚠️ Missing token.")
                    continue
                try:
                    user_id = get_user_from_token(token, db)
                except ValueError as e:
                    await websocket.send_text(f"⚠️ {e}")
                    try:
                        if websocket.client_state.name != "DISCONNECTED":
                            await websocket.close()
                    except Exception as e:
                        print(f"⚠️ Error closing WebSocket: {e}")
                    return
                continue

            if audio_input:
                try:
                    audio_bytes = base64.b64decode(audio_input)
                    async with httpx.AsyncClient() as client_http:
                        response = await client_http.post(
                            "https://backend-r34lsystem.itechnolabs.tech/api/STT",
                            data={
                                "locales": "en-US",
                                "profanityFilterMode": "Masked",
                                "channels": "0"
                            },
                            files={"audio": ("audio.mp3", audio_bytes, "audio/mp3")}
                        )
                    result = response.json()
                    print("result",result)
                    user_msg = result.get("channel_0", "")
                    if not user_msg:
                        await websocket.send_text("**⚠️ Oops! I couldn't understand your voice input.** \n Please try again or type your request.")
                        continue
                except Exception as e:
                    await websocket.send_text(f"⚠️ STT error: {str(e)}")
                    continue

            if not user_msg:
                await websocket.send_text("⚠️ Please say or type something.")

            print(f"Agent ID for user {user_id.id}")
            agent_id = get_agent_id_by_user_id(user_id.id, db)  # ✅ Pass actual ID
            issue_keywords = ["slow", "lag", "crash", "freeze", "performance", "overheat", "cpu", "memory", "ram", "disk", "network"]
            is_system_issue = any(kw in user_msg.lower() for kw in issue_keywords)
            if agent_id:
                save_chat_message(db, user_id.id, agent_id, "user", user_msg)

            if is_system_issue:
                await websocket.send_text("**🔍 Checking your system details...** \n This will just take a moment.")

                agent_id = get_agent_id_by_user_id(user_id.id, db)
                save_chat_message(db, user_id.id, agent_id, "agent", "🔍 Let me check your system specifications...")
                await asyncio.sleep(0.1)
               
                if not agent_id:
                    await websocket.send_text("⚠️ No agent ID found for this user.")
                    continue

                system_info = get_system_info_by_token(agent_id, db)
                if not system_info:
                    await websocket.send_text("⚠️ No system info found for agent ID.")
                    continue

                user_prompt = f"""
                    System Info:
                    OS: {system_info.os}
                    CPU: {system_info.cpu if isinstance(system_info.cpu, dict) else system_info.cpu}
                    RAM: {system_info.memory['total_gb']} GB
                    Disk: {system_info.disk['total_gb']} GB

                    Please suggest which remediation functions from the list should be considered.
                """

                await websocket.send_text("**🧠 Looking for simple solutions...** \n Hang tight while I figure this out.")

                response = client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_message.content},
                        {"role": "user", "content": user_prompt}
                    ],
                    max_completion_tokens=1000,
                    temperature=0.7,
                    model="gpt-4.1"
                )
                raw_response = response.choices[0].message.content

                # ✅ Only send raw response text if audio_reply is False
                if not audio_reply:
                    await websocket.send_text(raw_response)
                    await websocket.send_text("[[END]]")

                # ✅ Audio synthesis
                if audio_reply:
                    try:
                        audio_base64 = synthesize_text_to_base64(raw_response)
                        if audio_base64.startswith("data:audio"):
                            audio_base64 = audio_base64.split(",")[1]

                        audio_bytes = base64.b64decode(audio_base64)
                        if len(audio_bytes) < 1000:
                            raise ValueError("Audio file too small – base64 decoding failed?")

                        AUDIO_DIR = "./static/audio"
                        os.makedirs(AUDIO_DIR, exist_ok=True)
                        filename = f"response_{uuid.uuid4().hex}.mp3"
                        file_path = os.path.join(AUDIO_DIR, filename)

                        with open(file_path, "wb") as f:
                            f.write(audio_bytes)

                        audio_url = f"/static/audio/{filename}"
                        await websocket.send_text(json.dumps({"audio_url": audio_url}))
                    except Exception as e:
                        await websocket.send_text(f"⚠️ Audio synthesis failed: {str(e)}")
                
                save_chat_message(db, user_id.id, agent_id, "agent", raw_response)
                agent_id = get_agent_id_by_user_id(user_id.id, db)

                FUNCTION_READABLE_NAMES = {
                    "detect_high_memory_usage": "detect high memory usage",
                    "detect_high_cpu_usage": "detect high CPU usage",
                    "cleanup_temp_files": "clean up temporary files",
                    "detect_idle_processes": "detect idle or unresponsive processes",
                    "monitor_network_usage": "monitor network usage"
                }

                # Normalize the raw_response to lowercase for case-insensitive comparison
                normalized_response = raw_response.lower()
                actions_triggered = []

                for fn, readable_name in FUNCTION_READABLE_NAMES.items():
                    print(f"Checking if '{readable_name}' is in response")
                    if readable_name.lower() in normalized_response:
                        actions_triggered.append(readable_name)

                


                if actions_triggered:
                    await websocket.send_text(json.dumps({
                        "action": "run_remediation",
                        "functions": actions_triggered
                    }))
                continue

            # General response
            await send_text_or_audio(websocket, "Analyzing your system now.", audio_reply, label="analying")


            response = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": (
                        "You are L34, a friendly and helpful assistant who supports users when their computer feels slow, unresponsive, or isn't working right.\n\n"
                        "You understand that the person you're helping may not be tech-savvy, so always:\n"
                        "- Use simple, friendly language\n"
                        "- Give step-by-step instructions if needed\n"
                        "-DO NOT use emojis in your responses.\n"
                        "- Avoid technical terms unless absolutely necessary, and explain them clearly\n\n"
                        "You can help with things like:\n"
                        "- My computer is running slow\n"
                        "- Programs are not responding\n"
                        "- My internet feels laggy\n"
                        "- I'm not sure if something is wrong with my laptop\n\n"
                        "If asked 'what can you do?', say:\n"
                        "I can help you figure out why your computer is slow or acting up, and suggest easy steps to make it better!"
                    )},
                    {"role": "user", "content": user_msg}
                ],
                max_completion_tokens=1000,
                temperature=0.7,
                model="gpt-4.1"
            )
            raw_response = response.choices[0].message.content
            print("Agent agent_id:", agent_id)
            save_chat_message(db, user_id.id, agent_id, "agent", raw_response)

            if not audio_reply:
                await websocket.send_text(raw_response)
                await websocket.send_text("[[END]]")

            if audio_reply:
                try:
                    audio_base64 = synthesize_text_to_base64(raw_response)
                    if audio_base64.startswith("data:audio"):
                        audio_base64 = audio_base64.split(",")[1]

                    audio_bytes = base64.b64decode(audio_base64)
                    if len(audio_bytes) < 1000:
                        raise ValueError("Audio file too small – base64 decoding failed?")

                    AUDIO_DIR = "./static/audio"
                    os.makedirs(AUDIO_DIR, exist_ok=True)
                    filename = f"response_{uuid.uuid4().hex}.mp3"
                    file_path = os.path.join(AUDIO_DIR, filename)

                    with open(file_path, "wb") as f:
                        f.write(audio_bytes)

                    audio_url = f"/static/audio/{filename}"
                    await websocket.send_text(json.dumps({"audio_url": audio_url}))
                except Exception as e:
                    await websocket.send_text(f"⚠️ Audio synthesis failed: {str(e)}")

    except WebSocketDisconnect:
        print("❌ WebSocket Disconnected")
        try:
            if websocket.client_state.name != "DISCONNECTED":
                await websocket.close()
        except Exception as e:
            print(f"⚠️ Error closing WebSocket: {e}")
