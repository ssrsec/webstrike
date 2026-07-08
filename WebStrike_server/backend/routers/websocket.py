"""
WebSocket：Agent 长连接、控制台实时控制
"""
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from core.config import settings
from core.security import decode_access_token
from core.database import db
from services.ws_hub import hub
from services.agent_request_auth import verify_agent_ws_auth
from services.agent_lexicon import encode_action, encode_rt_cmd

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket(settings.AGENT_WS_AGENT_SUFFIX)
async def websocket_agent(websocket: WebSocket):
    await websocket.accept()
    agent_id = websocket.query_params.get("agent_id")
    ts = websocket.query_params.get("a_ts")
    nonce = websocket.query_params.get("a_n")
    sig = websocket.query_params.get("a_s")
    agent_token = websocket.query_params.get("a_tk")
    if not agent_id:
        await websocket.close(code=4000)
        return
    if not verify_agent_ws_auth(
        path=websocket.url.path,
        agent_id=agent_id,
        ts_raw=ts,
        nonce=nonce,
        sig=sig,
    ):
        await websocket.close(code=4001)
        return
    ag = await db.get_collection("agents").find_one({"agent_id": agent_id})
    if not ag:
        await websocket.close(code=4001)
        return
    if str(ag.get("auth_token") or "").strip() != str(agent_token or "").strip():
        await websocket.close(code=4001)
        return
    await hub.add_agent_ws(agent_id, websocket)
    logger.info("agent ws connected %s", agent_id)
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "proxy_response":
                hub.resolve_proxy(data.get("request_id"), data)
            elif msg_type == "cookies_response":
                hub.resolve_cookies(data.get("request_id"), data)
            elif msg_type == "headers_response":
                hub.resolve_headers(data.get("request_id"), data)
            elif msg_type == "storage_response":
                hub.resolve_storage(data.get("request_id"), data)
            elif msg_type == "realtime_result":
                hub.resolve_realtime(str(data.get("command_id") or ""), data)
                await hub.forward_to_operator(agent_id, data)
            elif msg_type == "realtime_event":
                await hub.forward_to_operator(agent_id, data)
            elif msg_type == "pong":
                pass
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning("agent ws error %s: %s", agent_id, e)
    finally:
        await hub.remove_agent_ws(agent_id, websocket)
        logger.info("agent ws disconnected %s", agent_id)


@router.websocket(settings.AGENT_WS_OPERATOR_SUFFIX)
async def websocket_operator(websocket: WebSocket):
    await websocket.accept()
    agent_id = websocket.query_params.get("agent_id")
    token = websocket.query_params.get("token", "")
    if not agent_id:
        await websocket.close(code=4000)
        return
    ws_ok = False
    if settings.ADMIN_WS_SECRET and token == settings.ADMIN_WS_SECRET:
        ws_ok = True
    elif token:
        payload = decode_access_token(token)
        ws_ok = bool(payload and payload.get("sub"))
    if not ws_ok:
        await websocket.close(code=4001)
        return
    await hub.set_operator(agent_id, websocket)
    logger.info("operator ws connected for agent %s", agent_id)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "realtime_command" and "cmd" in data:
                data["cmd"] = encode_rt_cmd(data["cmd"])
            ok = await hub.send_to_agent(agent_id, data)
            if not ok:
                await websocket.send_json(
                    {"type": "error", "message": "agent_ws_offline"}
                )
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning("operator ws error: %s", e)
    finally:
        await hub.remove_operator(agent_id, websocket)
