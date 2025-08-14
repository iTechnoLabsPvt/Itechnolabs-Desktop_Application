import json
import os
import platform
import re
import subprocess
import requests
from dotenv import load_dotenv
from openai import AzureOpenAI
from sqlalchemy.orm import Session
from database import database
from models.models import Logs
from semantic_search import semantic_search_logs
load_dotenv()
azure_endpoint = os.getenv("AZURE_ENDPOINT")
api_version = os.getenv("AZURE_VERSION")

client = AzureOpenAI(
    api_version=api_version,
    azure_endpoint=azure_endpoint,
    api_key=os.getenv("AZURE_SPEECH_KEY")
)

def classify_command_safety(command: str) -> str:
    if not command:
        return "unknown"

    critical_keywords = [
        "kill", "reboot", "shutdown", "rm -rf", "init 0", "halt", "poweroff",
        "reinstall", "purge", "format", "dd if=", "mkfs", "systemctl reboot",
        "shutdown -h", "shutdown -r", "init 6", "--logout", "taskkill", "shutdown /s", "shutdown /r",
        "del /f", "erase", "rd /s /q", "bcdedit", "bootrec",
        "powershell remove-item", "remove-item", "stop-computer", "restart-computer",
        "logoff", "sudo rm -rf /", "diskutil erasedisk", "nvram -c", "shutdown -h now",
        "shutdown -r now", "launchctl", "killall", "csrutil disable",
        "restart-service", "remove-computer", "remove-item -recurse", "remove-item -force",
        "remove-item -path", "remove-item -literalpath", "remove-item -confirm:$false",
    ]

    lower_command = command.lower()
    for keyword in critical_keywords:
        if keyword in lower_command:
            return "critical"

    return "pending"

import re

def ask_gpt(prompt, system_msg):
    try:
        response = client.chat.completions.create(
            model="gpt-4.1",
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        content = response.choices[0].message.content.strip()

        # Parse explanation, doc, command
        explanation = re.search(r"/\* Explanation: \*/(.*?)(/\*|$)", content, re.DOTALL)
        doc_url_match = re.search(
            r"/\* (Microsoft Learn Article|Documentation URL|Apple Docs URL): \*/\s*(https?://[^\s]+)", 
            content, 
            re.DOTALL
        )
        command_match = re.search(r"/\* Self-Healing Command \*/(.*?)$", content, re.DOTALL)

        # Clean and format the command
        raw_command = command_match.group(1).strip() if command_match else ""
        cleaned_lines = [
            line.strip()
            for line in raw_command.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        is_windows = any(kw in prompt.lower() for kw in ["windows", "powershell", "cmd"])
        if is_windows:
            combined_command = "powershell -Command \"" + "; ".join(cleaned_lines).replace('"', '`"') + "\""

        else:
            combined_command = " && ".join(cleaned_lines)  

        if combined_command.startswith("bash &&"):
            combined_command = combined_command[len("bash &&"):].strip()

        if doc_url_match:
            doc_url = doc_url_match.group(2).strip()
        else:
            doc_url_match = re.search(r"https?://[^\s]+", content)
            doc_url = doc_url_match.group(0).strip() if doc_url_match else "N/A"

        return {
            "full_response": content,
            "explanation": explanation.group(1).strip() if explanation else None,
            "doc_url": doc_url,
            "command": combined_command if combined_command else None
        }
    except Exception as e:
        return {"full_response": f"Error: {e}", "explanation": None, "doc_url": "N/A", "command": None}



# ================== WINDOWS ==================
def validate_microsoft_url(url: str) -> bool:
    if not url.startswith("https://learn.microsoft.com/"):
        return False
    try:
        resp = requests.head(url, allow_redirects=True, timeout=3)
        return resp.status_code == 200
    except requests.RequestException:
        return False

def get_microsoft_doc(error_code):
    endpoint = "https://learn.microsoft.com/api/search"
    params = {
        "search": f"'{error_code}'",
        "scope": "Learn",
        "locale": "en-us",
        "take": 1
    }

    try:
        resp = requests.get(endpoint, params=params, timeout=5)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if results:
            url = results[0].get("url", "")
            if validate_microsoft_url(url):
                return url
    except requests.RequestException:
        pass

    return "N/A"

def generate_prompt_windows(log):
    doc = get_microsoft_doc(log.message[:50])
    return f"""
    You are a system assistant that runs on Windows or Linux.

    Your job is to detect problems from system logs and provide *automated, non-destructive terminal commands* that can safely fix the problem (self-healing).

    Here is the log entry:

    ---
    Timestamp: {log.timestamp}
    Source: {log.source}
    Severity: {log.severity}
    Message: {log.message}
    ---

    Respond with:

    1. A simple explanation of the issue.
    2. Microsoft Learn or official KB article: {doc}
    3. A **terminal command that resolves the issue**, specific to Windows or Linux.
    4. Only include commands that are:
    - Safe
    - Commonly used for fixing issues like this
    - Can run non-interactively

    Respond ONLY with a list of terminal commands (no comments or explanation).
    - The explanation
    - The URL
    - A single **PowerShell** command that can be run as one line
    - Do NOT use `&&` — use PowerShell-compatible chaining like `;`
    - Do NOT include comments, explanations, or multiple blocks of text

    Format your response exactly like this:
    ---
    /* Explanation: */
    <short summary of what’s wrong>

    /* Microsoft Learn Article (URL): */
    {doc}

    /* Self-Healing Command */
    <your-command-here>  # combine using ; if needed; otherwise single command
    If no valid fix, return: NONE
    """


# ================== LINUX ==================
def search_kernel_docs(keyword):
    return f"https://www.kernel.org/doc/html/latest/search.html?q={keyword}"

def search_linux_docs(keyword):
    try:
        result = subprocess.run(["apropos", keyword], capture_output=True, text=True, timeout=5)
      
        if result.returncode == 0 and result.stdout.strip():
            return "\n".join(f"man {line.split()[0]}" for line in result.stdout.splitlines() if line.strip())[:3]
    except:
        pass
    return search_kernel_docs(keyword)

def generate_prompt_linux(log):
    doc = search_linux_docs(log.message.split()[0])
    return f"""
You are a Linux system assistant.

Log:
Timestamp: {log.timestamp}
Source: {log.source}
Severity: {log.severity}
Message: {log.message}

Respond with:

1. A simple explanation of the issue.
2. A real URL to Linux documentation or man page if it exists.
3. One or more *safe terminal commands* that resolve the issue.

Respond in this format:
---
/* Explanation: */
<...>
/* Documentation URL: */
{doc}
/* Self-Healing Command */
bash
# command here
"""

# ================== MAC ==================
def search_mac_docs(keyword):
    try:
        result = subprocess.run(["apropos", keyword], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and result.stdout.strip():
            return "\n".join(f"man {line.split()[0]}" for line in result.stdout.splitlines() if line.strip())[:3]
    except:
        pass
    return f"https://developer.apple.com/search/?q={keyword}"

def generate_prompt_mac(log):
    doc = search_mac_docs(log.message.split()[0])
    return f"""
You are a macOS system assistant.

You will receive system logs in the following format:

Log:
Timestamp: {log.timestamp}
Source: {log.source}
Severity: {log.severity} 
Message: {log.message}

Your task:

1. Analyze the log message and explain the cause.
2. Provide a relevant Apple Developer or Support documentation URL if available.
3. Based on the severity:
   - If severity is "error", try to suggest a safe command only if it doesn't risk system stability.

Respond strictly in this format:

---
/* Explanation: */
<...>
/* Apple Docs URL: */
{doc}
/* Self-Healing Command */
bash
# commands
"""

# ================== DISPATCH ==================
def dispatch_by_os(log):
    error_code = log.error_code

    print(f"🔍 Trying RAG retrieval for log: {log.message} [OS: {log.os_type}, ErrorCode: {error_code}]")
    results = semantic_search_logs(log.message, error_code=error_code, os_type=log.os_type)
    print(results)

    if results:
        top_result = results[0]
        score = top_result.get("@search.score", 0)
        if score > 0.80:
            print(f"✅ Found similar resolution via vector search (score: {score})")
            return {
                "full_response": top_result.get("resolution", ""),
                "explanation": top_result.get("logText", ""),
                "doc_url": top_result.get("docurl", ""),
                "command": top_result.get("commands", "")
            }

    else:
        print("⚠️ No strong vector match found, falling back to LLM reasoning.")

        windows_types = ["Windows", "Windows_NT"]
        linux_types = ["Linux", "linux"]
        mac_types = ["Darwin", "Mac", "macOS", "mac"]

        if log.os_type in windows_types:
            prompt = generate_prompt_windows(log)
            return ask_gpt(prompt, "You are a safe Windows assistant.")

        elif log.os_type in linux_types:
            prompt = generate_prompt_linux(log)
            return ask_gpt(prompt, "You are a safe Linux assistant.")

        elif log.os_type in mac_types:
            prompt = generate_prompt_mac(log)
            return ask_gpt(prompt, "You are a safe macOS assistant.")

        else:
            return {
                "full_response": None,
                "explanation": "Unsupported operating system.",
                "doc_url": "N/A",
                "command": "",
            }

    
#

# ================== PROCESS AND UPDATE LOGS ==================



def process_and_update_logs():
    db: Session = database.SessionLocal()

    try:
        logs = db.query(Logs).filter(
            Logs.resolution == None,
            Logs.command == None
        ).all()

        for i, log in enumerate(logs):
            print(f"\nProcessing Log {i + 1} — {log.source}")
            result = dispatch_by_os(log)

            if not result:
                continue

            try:
                resolution = result["explanation"]
                command = result["command"]
                doc = result["doc_url"]
                status = classify_command_safety(command)


                keyword = log.message.split()[0]  # basic keyword extraction

                log.resolution = resolution
                log.command = command
                log.url = doc
                log.status = status


                db.add(log)
                db.commit()
                db.refresh(log)

                print(f"\nUpdated Log ID {log.id}:\n{json.dumps({'resolution': resolution, 'command': command, 'url': doc}, indent=2)}")
                print("=" * 80)

                # Print structured output
                print(f"\n📘 Explanation: {result['explanation']}")
                print(f"🔗 Documentation: {result['doc_url']}")
                print(f"🛠️ Command:\n{result['command']}")

                # Escalate to LIA if needed
                if result["doc_url"] == "N/A" and result["command"]:
                    asyncio.run(escalate_to_lia_via_ws(log, result["explanation"], result["command"]))

            except Exception as e:
                raise e 
                print(f"❌ Error processing log {log.id}: {e}")

    finally:
        db.close()





import asyncio
import websockets
import json

LIA_WS_URL = "ws://localhost:8000/ws/chatbot"

async def escalate_to_lia_via_ws(log, explanation, command):
    try:
        async with websockets.connect(LIA_WS_URL) as ws:
            await ws.send(json.dumps({
                "token": "system",
                "message": (
                    f"⚠️ I found a potential fix, but it’s not backed by official docs.\n\n"
                    f"📝 **Explanation:** {explanation}\n"
                    f"💡 **Suggested Command:**\n``` {command} ```\n"
                    f"📍 Source: {log['source']}\n📆 Timestamp: {log['timestamp']}\n"
                    f"❓ Would you like to run this command on your system? Reply with **yes** or **no**."
                ),
                "audio_reply": False
            }))
    except Exception as e:
        print(f"❌ LIA escalation failed: {e}")


def main():

    process_and_update_logs()

if __name__ == "__main__":
    main()

