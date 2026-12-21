"""PIN pairing: a PC joins the manager without anyone copying the agent token by hand (server.PairRequests).

  POST /api/pair/request          {clientId, name}  -> {pollId, pin, expiresIn}; open; 429 over the limits
  GET  /api/pair/request/{pollId}                   -> {state}; open; approved adds {agentToken, agentPath}, once
  DELETE /api/pair/request/{pollId}                 -> {ok}; open; the PC cancelled, 404 if no longer pending
  GET  /api/pair/pending                            -> {pending: [{id, name, clientId, createdAt}]}
  POST /api/pair/approve          {id, pin}         -> {ok}; 400 wrong PIN, 404 no such pending request
  POST /api/pair/reject           {id}              -> {ok}; 404 no such pending request
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from automaton_manager.server import ServerContext
from automaton_manager.server.access import PairRequests
from automaton_manager.server.access.AuthGate import PeerAddress

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

AGENT_PATH = "/ws/agent"
MAX_NAME = 128
NO_REQUEST = "That PC is no longer asking to connect."


class RequestBody(BaseModel):
    clientId: str = Field(min_length=1, max_length=MAX_NAME)
    name: str = Field(max_length=MAX_NAME)

    @field_validator("name")
    @classmethod
    def _Name(cls, value: str) -> str:
        value = value.strip()
        if value == "":
            raise ValueError("the PC needs a name")
        return value


class ApproveBody(BaseModel):
    id: str = Field(max_length=MAX_NAME)
    pin: str = Field(max_length=16)


class RejectBody(BaseModel):
    id: str = Field(max_length=MAX_NAME)


def _Requests(request: Request) -> PairRequests.PairRequests:
    return ServerContext.FromRequest(request).pairing


@router.post("/api/pair/request")
def RequestPairing(body: RequestBody, request: Request) -> dict:
    address = PeerAddress(request)
    try:
        pairRequest = _Requests(request).Create(body.clientId, body.name, address)
    except PairRequests.TooManyRequests:
        log.warning("pairing request from %s refused: too many open requests", address)
        raise HTTPException(429, "Too many PCs are asking to connect right now. Try again in a few minutes.",
                            headers={"Retry-After": "60"}) from None
    log.info("%s (%s) asks to connect, from %s", body.name, body.clientId, address)
    return {"pollId": pairRequest.pollId, "pin": pairRequest.pin, "expiresIn": PairRequests.EXPIRE_SECONDS}


@router.get("/api/pair/request/{pollId}")
def PollPairing(pollId: str, request: Request) -> dict:
    state = _Requests(request).Poll(pollId)
    if state is None:
        raise HTTPException(404, "unknown pairing request")
    if state == PairRequests.APPROVED:
        return {"state": state, "agentToken": ServerContext.FromRequest(request).config.agentToken,
                "agentPath": AGENT_PATH}
    return {"state": state}


@router.delete("/api/pair/request/{pollId}")
def WithdrawPairing(pollId: str, request: Request) -> dict:
    if not _Requests(request).Withdraw(pollId):
        raise HTTPException(404, "unknown pairing request")
    log.info("a pairing request was cancelled on its PC")
    return {"ok": True}


@router.get("/api/pair/pending")
def PendingPairings(request: Request) -> dict:
    return {"pending": _Requests(request).PendingList()}


@router.post("/api/pair/approve")
def ApprovePairing(body: ApproveBody, request: Request) -> dict:
    outcome, pairRequest = _Requests(request).Approve(body.id, body.pin)
    if (outcome == PairRequests.APPROVE_UNKNOWN) or (pairRequest is None):
        raise HTTPException(404, NO_REQUEST)
    if outcome == PairRequests.APPROVE_LAST_WRONG_PIN:
        log.warning("pairing of %s rejected: wrong PIN %d times", pairRequest.name, PairRequests.MAX_WRONG_PINS)
        raise HTTPException(400, "Wrong PIN again: the request was rejected. Ask again from that PC.")
    if outcome == PairRequests.APPROVE_WRONG_PIN:
        left = PairRequests.MAX_WRONG_PINS - pairRequest.wrongPins
        raise HTTPException(400, f"Wrong PIN. Check the one shown on {pairRequest.name} ({left} "
                                 f"{'try' if (left == 1) else 'tries'} left).")
    log.info("pairing of %s (%s) approved", pairRequest.name, pairRequest.clientId)
    return {"ok": True}


@router.post("/api/pair/reject")
def RejectPairing(body: RejectBody, request: Request) -> dict:
    pairRequest = _Requests(request).Reject(body.id)
    if pairRequest is None:
        raise HTTPException(404, NO_REQUEST)
    log.info("pairing of %s (%s) rejected", pairRequest.name, pairRequest.clientId)
    return {"ok": True}
