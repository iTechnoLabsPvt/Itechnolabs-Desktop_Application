import os
import shutil
from uuid import uuid4
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional

from models.models import Logs, SystemMetrics
from database.database import get_db, initialize_db
import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
router = APIRouter()

# Create tables if they don't exist
initialize_db()

# ===== Pydantic Schemas =====
class CPUInfo(BaseModel):
    physical_cores: int
    total_cores: int
    cpu_usage_percent: float
    max_freq_mhz: Optional[float]
    min_freq_mhz: Optional[float]
    current_freq_mhz: Optional[float]
    per_core_usage_percent: List[float]

class MemoryInfo(BaseModel):
    total_gb: float
    available_gb: float
    used_gb: float
    percent_used: float

class SwapInfo(BaseModel):
    total_gb: float
    used_gb: float
    percent_used: float

class DiskInfo(BaseModel):
    total_gb: float
    used_gb: float
    free_gb: float
    percent_used: float

class BatteryInfo(BaseModel):
    percent: Optional[float]
    plugged_in: Optional[bool]
    time_left_secs: Optional[float]

class Metrics(BaseModel):
    agent_id: str
    os: str
    os_version: str
    hostname: str
    cpu: CPUInfo
    memory: MemoryInfo
    swap: SwapInfo
    disk: DiskInfo
    battery: BatteryInfo


# ===== API Endpoints =====
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt  
from sqlalchemy.orm import Session
from models.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")



from fastapi import Cookie, HTTPException, status, Depends, Request

def get_current_user(
    access_token: str = Cookie(None),
    db: Session = Depends(get_db),
):
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    try:
        payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("id")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        return user
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )


def get_user_from_token(token: str, db: Session):
    # print("Received token:", token)

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        # print("Decoded payload:", payload)
        user_id: int = payload.get("id")
        if user_id is None:
            raise ValueError("Token payload does not contain 'id'")

        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise ValueError("User not found")

        return user

    except JWTError as e:
        print("JWT error:", e)
        raise ValueError("Invalid or tampered token")
    
############################ Main User Profile Endpoints ############################
@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "phone": current_user.phone,
        "profile_pic": current_user.profile_pic,
        "full_name": current_user.name,
        "is_active": current_user.is_verified,
    }

@router.put("/update-profile")
async def update_profile(
    full_name: str = Form(...),
    phone: str = Form(...),
    profile_pic: UploadFile = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.name = full_name
    user.phone = phone

    if profile_pic:
        # Create directory if not exists
        upload_dir = "static/profilepictures"
        os.makedirs(upload_dir, exist_ok=True)

        # Generate unique filename
        ext = os.path.splitext(profile_pic.filename)[1]
        filename = f"{user.id}_{uuid4().hex}{ext}"
        file_path = os.path.join(upload_dir, filename)

        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(profile_pic.file, buffer)

        # Store relative path in DB
        user.profile_pic = f"/{file_path}"

    db.commit()
    return {"message": "Profile updated"}

############################# System Metrics Endpoints ############################
@router.post("/submit_metrics/")
async def submit_metrics(data: Metrics, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    existing_metrics = db.query(SystemMetrics).filter(current_user.id == SystemMetrics.user_id).first()


    if existing_metrics:
        existing_metrics.os = data.os
        existing_metrics.os_version = data.os_version
        existing_metrics.hostname = data.hostname
        existing_metrics.cpu = data.cpu.dict()
        existing_metrics.memory = data.memory.dict()
        existing_metrics.swap = data.swap.dict()
        existing_metrics.disk = data.disk.dict()
        existing_metrics.battery = data.battery.dict()

        db.commit()
        db.refresh(existing_metrics)
        user_id = current_user.id
        return {"message": "✅ Metrics updated", "id": existing_metrics.id, "user_id": user_id}
    else:
        user_id = current_user.id
        new_metrics = SystemMetrics(
            user_id=user_id,
            agent_id=data.agent_id,
            os=data.os,
            os_version=data.os_version,
            hostname=data.hostname,
            cpu=data.cpu.dict(),
            memory=data.memory.dict(),
            swap=data.swap.dict(),
            disk=data.disk.dict(),
            battery=data.battery.dict()
        )
        db.add(new_metrics)
        db.commit()
        db.refresh(new_metrics)
        return {"message": "✅ New metrics saved", "id": new_metrics.id, "user_id": user_id} 



@router.get("/metrics/")
def get_metrics(db: Session = Depends(get_db)):
    return db.query(SystemMetrics).all()

from datetime import datetime,timedelta
from sqlalchemy import and_, func
import re


class LogCreate(BaseModel):
    agent_id: str
    timestamp: datetime
    source: str
    severity: str
    message: str
    resolution: Optional[str] = None
    command: Optional[str] = None
    status: Optional[str] = "pending"  
    error_code: Optional[str] = None    
    os_type: Optional[str] = None   
    os_version: Optional[str] = None

def clean_string(s: str) -> str:
    return s.replace('\x00', '').strip()

def normalize_log_message(message: str) -> str:
    message = message.replace('\x00', '').strip()

    message = re.sub(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{6}[+-]\d{4}', '', message)
    message = re.sub(r'<en\d+>', '<en*>', message)
    message = re.sub(r'band \d+(\.\d+)?GHz', 'band *GHz', message)
    message = re.sub(
        r'BluetoothCoexSet\w+: <en\*> Failed to get BT Coex (config|profiles)( for band \*GHz)? <(Operation not supported|OpNotSupported)>',
        'BluetoothCoexSet*: <en*> Failed to get BT Coex * <OpNotSupported>',
        message
    )
    message = re.sub(r'MEMORYSTATUS_CMD_CONVERT_MEMLIMIT_MB\(-?\d+\)', 'MEMORYSTATUS_CMD_CONVERT_MEMLIMIT_MB(*)', message)
    message = re.sub(r'returned -1 \d+ \([^)]+\)', 'returned -1 * (Invalid argument)', message)
    message = re.sub(r'PID \d+', 'PID *', message)
    message = re.sub(r'coalition id: \d+', 'coalition id: *', message)
    message = re.sub(r'ret -1, errno \d+', 'ret -1, errno *', message)
    message = re.sub(r'\[\d+\]', '[*]', message)
    message = re.sub(r'launchd\[\d+\]', 'launchd[*]', message)
    message = re.sub(r'\[gui/\d+/[^\]]+\]', '[gui/*/*]', message)
    message = re.sub(r'Activity ID: 0x[0-9a-fA-F]+', 'Activity ID: 0x*', message)
    message = re.sub(r'Parent ID: 0x[0-9a-fA-F]+', 'Parent ID: 0x*', message)
    message = re.sub(r'MacOS error: -\d+', 'MacOS error: -*', message)
    message = re.sub(r'Code=\d+', 'Code=*', message)
    message = re.sub(r'"error":".*?"', '"error":"<masked>"', message)
    message = re.sub(r'^localhost \w+\[\*\]: ', '', message)
    message = re.sub(
        r'ViewBridge to .*? Terminated: Error Domain=.*? Code=\d+ .*?NSViewBridgeErrorCanceled',
        'ViewBridge to * Terminated: ViewBridgeErrorCanceled',
        message
    )
    message = re.sub(
    r'(E: Failed to fetch )https?://[^\s]+/by-hash/SHA256/[a-fA-F0-9]+',
    r'\1<ubuntu-hash-url>',
    message
    )
    message = re.sub(r'so_gencnt: \d+', 'so_gencnt: *', message)
    message = re.sub(r'flow: 0x[0-9a-fA-F]+', 'flow: 0x*', message)
    message = re.sub(r'bytes in/out: \d+/\d+', 'bytes in/out: */*', message)
    message = re.sub(r'pkts in/out: \d+/\d+', 'pkts in/out: */*', message)
    message = re.sub(r'error: \d+', 'error: *', message)
    message = re.sub(r'so_error: \d+', 'so_error: *', message)
    message = re.sub(r'svc/tc: \d+', 'svc/tc: *', message)
    message = re.sub(r'rtt(var)?: [\d.]+ ms', r'rtt\1: * ms', message)
    message = re.sub(r'base_rtt: [\d.]+ ms', 'base_rtt: * ms', message)
    message = re.sub(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}', '<uuid>', message)
    message = re.sub(r'0x[0-9a-fA-F]+', '0x*', message)
    message = re.sub(r'<ck\w+operation: .*?>', '<ckoperation>', message)
        # Normalize process names with optional PID (e.g., 'code helper:606', 'python:51221')
    message = re.sub(r'process: [\w\s\-]+:\d+', 'process: *', message)

    # General pattern for "code=..." and "domain=..." error objects
    message = re.sub(r'code=[\d\*]+', 'code=*', message)
    message = re.sub(r'domain=[^ ]+', 'domain=*', message)

    # Normalize error messages inside quotes or after 'error='
    message = re.sub(r'error\s*=\s*["\']?<[^>\'"]+>?', 'error=<masked>', message)
    message = re.sub(r'"error": ?"?[^",\}]+?"?(?=[,}])', '"error":"<masked>"', message)
    message = re.sub(r'"nslocalized(description|failurereason|debugdescription)": ?"[^"]+"', r'"\1":"<masked>"', message)

    # Handle NSOSStatusErrorDomain codes or variants like:
    # NSOSStatusErrorDomain Code=-10875 "..." => NSOSStatusErrorDomain Code=* "<masked>"
    message = re.sub(r'NS(OSStatus|URLError|Cocoa)ErrorDomain Code=[-\d]+', r'NS\1ErrorDomain Code=*', message)

    # Mask known verbose Apple log patterns
    message = re.sub(r'\[\w+\.\d+\.\d+(?:\.\d+)*:?\d*\]', '[*]', message)
    message = re.sub(r'nw_(\w+)_report.*', 'nw_connection_event: *', message)
    message = re.sub(r'\(libquic\.dylib\).*?quic_\w+.*?\[.*?\]', '(libquic.dylib) [quic]: *', message)

    # Normalize sandbox & XPC bootstrap errors
    message = re.sub(r'error\s*=\s*\d+: sandbox restriction', 'error=* sandbox restriction', message)
    message = re.sub(r'xpc_error=\[\d+: .*?\]', 'xpc_error=[*]', message)
    message = re.sub(r'failed to do a bootstrap look-up: .*', 'bootstrap lookup failed', message)

    # Generalize MAC error
    message = re.sub(r'macos error: -\d+', 'macos error: -*', message)

    # Normalize generic Apple private content
    message = re.sub(r'<private>', '*', message)
    message = re.sub(r'<masked>', '*', message)

    return message.strip()

def deduplicate_logs(log_lines: list[str]) -> list[str]:
    seen = set()
    unique_logs = []

    for line in log_lines:
        normalized = normalize_log_message(line)
        if normalized not in seen:
            seen.add(normalized)
            unique_logs.append(line)  # Save original line, or use `normalized` if preferred

    return unique_logs

@router.post("/save-logs", summary="Save a log entry")
def save_log(log: LogCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):

    normalized_message = normalize_log_message(log.message).lower().strip()


    # 1. If there's already an unresolved log with same message, don't save again
    unresolved_log = db.query(Logs).filter(
        Logs.user_id == current_user.id,
        func.trim(func.lower(Logs.message)) == normalized_message,
        Logs.status != "resolved"
    ).first()
    # print(f"Unresolved log found: {unresolved_log}")

    if unresolved_log:
        # If somehow marked as something else (e.g. error), force it back to pending
        if unresolved_log.status != "pending":
            unresolved_log.status = "pending"
            db.commit()
        return {"status": "duplicate", "log_id": unresolved_log.id}

    # 2. Optionally, mark old resolved logs of same message again
    old_logs = db.query(Logs).filter(
        Logs.user_id == current_user.id,
        func.trim(func.lower(Logs.message)) == normalized_message,
        Logs.status == "resolved"
    ).all()
    # print(f"Old logs found: {old_logs}")

    for old_log in old_logs:
        old_log.status = "resolved"  # No change, just for clarity

    # 3. Insert new log as "pending"
    log_entry = Logs(
        user_id=current_user.id,
        agent_id=clean_string(log.agent_id),
        timestamp=log.timestamp,
        source=clean_string(log.source),
        severity=clean_string(log.severity),
        message=normalized_message,  # ✅ Use the cleaned message
        resolution=clean_string(log.resolution) if log.resolution else None,
        command=clean_string(log.command) if log.command else None,
        status="pending",
        error_code=clean_string(log.error_code) if log.error_code else None,
        os_type=clean_string(log.os_type) if log.os_type else None,        # ✅ Added
        os_version=clean_string(log.os_version) if log.os_version else None 
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    return {"status": "success", "log_id": log_entry.id}





class ErrorLogs(BaseModel):
    id: int
    timestamp: datetime
    source: str
    severity: str
    message: str
    resolution: Optional[str]
    command: Optional[str]
    status: str

    class Config:
        orm_mode = True

@router.get("/get-logs", response_model=List[ErrorLogs])
def get_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    logs = db.query(Logs).filter(
        Logs.user_id == current_user.id,
        Logs.command.isnot(None)  # Only logs with command
    ).order_by(Logs.timestamp.desc()).all()

    return logs


from sqlalchemy import or_


@router.get("/logs-to-execute", response_model=List[ErrorLogs])
def get_logs_to_execute(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Logs).filter(
        Logs.user_id == current_user.id,
        or_(
            Logs.status == "pending",
            Logs.status == "critical"
        ),
        Logs.command.isnot(None)
    ).order_by(Logs.timestamp.asc()).all()

class MarkExecuted(BaseModel):
    status: str
@router.post("/logs/{log_id}/mark-executed")
def mark_log_executed(log_id: int,req_data:MarkExecuted, db: Session = Depends(get_db),current_user: User = Depends(get_current_user)):
    log = db.query(Logs).filter(Logs.id == log_id, Logs.user_id == current_user.id).first()
    print(log,'>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>.',req_data.status)
    if log:
        log.status = req_data.status
        db.commit()
        return {"status": "marked"}
    return {"status": "not_found"}

from fastapi.responses import JSONResponse
from websocket_manager import manager


class AlertData(BaseModel):
    log_id: str
    process_name: str
    cpu_usage: float

@router.post("/alerts/cpu")
async def receive_cpu_alert(
    alert: AlertData,
    request: Request,
    current_user: User = Depends(get_current_user)
):
    # Compose message with options
    message = {
        "type": "cpu_alert",
        "message": f"{alert.process_name} is using {alert.cpu_usage:.2f}% CPU. Do you want to terminate it?",
        "options": {
            "terminate": "yes",
            "stop": "no"
        },
        "log_id": alert.log_id,
        "process_name": alert.process_name,
        "cpu_usage": alert.cpu_usage
    }
    await manager.send_personal_message(message, current_user.id)
    return JSONResponse(
        status_code=200,
        content={"message": "Alert received and sent to user"}
    )

class CriticalCommandData(BaseModel):
    log_id: int
    explanation: str
    command: str
    source: str
    timestamp: str

@router.post("/alerts/critical-command")
async def critical_command(
    critical_data: CriticalCommandData,
    current_user: User = Depends(get_current_user)
):
    # Compose message with options
    message_text = (
        f"⚠️ I may have found a possible solution, but it's not officially documented.\n\n"
        f"📝 What this means: {critical_data.explanation}\n"
        f"💡 Suggested command to fix it:\n```{critical_data.command}```\n"
        f"📍 Where I found this:\n```\n{critical_data.source}\n```\n"
        f"📆 When it was logged:\n```\n{critical_data.timestamp}\n```\n"
        f"❓ Would you like me to run this command for you? Reply with **yes** or **no**."
    )
    
    message = {
        "type": "critical_command",
        "text": message_text,
        "options": {
            "yes": "Execute the command",
            "no": "Don't execute"
        },
        "log_id": critical_data.log_id,
        "command": critical_data.command,
        "explanation": critical_data.explanation,
        "source": critical_data.source,
        "timestamp": critical_data.timestamp
    }
    await manager.send_personal_message(message, current_user.id)
    return JSONResponse(
        status_code=200,
        content={"message": "Critical command alert sent to user"}
    )

@router.post("/send-next-critical-log")
async def send_next_critical_log(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Find the next critical log with a command and send it to the user via WebSocket
    """
    # Get the next critical log that needs attention
    next_critical = db.query(Logs).filter(
        Logs.user_id == current_user.id,
        or_(
            # Logs.status == "pending",
            Logs.status == "critical"
        ),
        Logs.command.isnot(None)
    ).order_by(Logs.timestamp.asc()).first()
    
    if not next_critical:
        return JSONResponse(
            status_code=404,
            content={"message": "No critical logs found"}
        )
    
    # Prepare the critical command data
    critical_data = CriticalCommandData(
        log_id=next_critical.id,
        explanation=next_critical.message,
        command=next_critical.command,
        source=next_critical.source,
        timestamp=next_critical.timestamp.isoformat()
    )
    
    # Send the critical command alert
    await critical_command(critical_data, current_user)
    
    return JSONResponse(
        status_code=200,
        content={
            "message": "Next critical log sent to user",
            "log_id": next_critical.id
        }
    )

class CriticalCommandResponse(BaseModel):
    log_id: int
    response: str  # "yes" or "no"
    
@router.post("/alerts/critical-command-response")
async def handle_critical_command_response(
    response_data: CriticalCommandResponse,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Handle user response to critical command alerts
    """
    log = db.query(Logs).filter(
        Logs.id == response_data.log_id,
        Logs.user_id == current_user.id
    ).first()
    
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    
    if response_data.response.lower() == "yes":
        # User agreed to execute the command
        log.status = "pending"
        
        # Send confirmation message
        message = {
            "type": "command_approved",
            "text": f"✅ Command approved for execution:\n```{log.command}```\n\nThe system will now execute this command.",
            "log_id": log.id,
            "command": log.command
        }
        
    else:
        # User declined to execute the command
        log.status = "declined"
        
        # Send confirmation message
        message = {
            "type": "command_declined",
            "text": f"❌ Command execution declined:\n```{log.command}```\n\nThe command will not be executed.",
            "log_id": log.id
        }
    
    db.commit()
    
    # Send confirmation to user
    await manager.send_personal_message(message, str(current_user.id))
    
    return JSONResponse(
        status_code=200,
        content={
            "message": f"Response recorded: {response_data.response}",
            "log_id": log.id,
            "new_status": log.status
        }
    )

@router.post("/logs/{log_id}/update-status")
def update_log_status(log_id: int, status: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    log = db.query(Logs).filter(Logs.id == log_id, Logs.user_id == current_user.id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    
    log.status = status.get("status", log.status)
    db.commit()
    return {"status": "updated"}


@router.delete("/logs/{log_id}")
def delete_log(log_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    log = db.query(Logs).filter(Logs.id == log_id, Logs.user_id == current_user.id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    
    db.delete(log)
    db.commit()
    return {"status": "deleted"}