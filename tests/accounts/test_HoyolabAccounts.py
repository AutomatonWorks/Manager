import asyncio
import sys
import time
from pathlib import Path

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN
from FakeHoyolab import ACCOUNT, GENSHIN_UID, LTUID, ZZZ_UID, FakeHoyolab, GenshinNote

from automaton_manager.agent.accounts.HoyolabAccounts import FILE_NAME, AccountsWithGame, HoyolabAccounts
from automaton_manager.agent.Agent import Agent
from automaton_manager.desktop.hoyolab.AccountPreview import PreviewAccount
from automaton_manager.hoyolab.AccountStore import AccountStore
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi

# the agent's change check, every 3 s for real
FAST_POLL_SECONDS = 0.05


# stands in for DPAPI off Windows: reversible, and never the plain JSON
def _Seal(data: bytes) -> bytes:
    return bytes(255 - byte for byte in data)


def _Store(folder: Path) -> HoyolabAccounts:
    return HoyolabAccounts(folder, protect=_Seal, unprotect=_Seal)


def test_ANewAccountStartsWithOnlyThePickedGame(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)

    [saved] = store.Load()
    assert saved["enabled"] == ["genshin"]
    assert [enabled for _account, _uid, enabled in AccountsWithGame([saved], "zzz")] == [False]


def test_AddingASecondGameKeepsTheFirst(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)
    store.SetEnabled(LTUID, "zzz", uid=ZZZ_UID)

    assert store.Load()[0]["enabled"] == ["genshin", "zzz"]


def test_TurningAGameOffKeepsItsUidToTurnItBackOn(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)
    store.SetEnabled(LTUID, "zzz", uid=ZZZ_UID)

    store.SetDisabled(LTUID, "zzz")
    assert (store.Load()[0]["enabled"], store.Load()[0]["uids"]["zzz"]) == (["genshin"], ZZZ_UID)
    store.SetEnabled(LTUID, "zzz")
    assert store.Load()[0]["enabled"] == ["genshin", "zzz"]


@pytest.mark.skipif(sys.platform != "win32", reason="the Accounts menu is the Windows client's")
def test_AnAccountGoesByTheNameTheUserGaveIt(tmp_path: Path) -> None:
    from automaton_manager.desktop.hoyolab.AccountsMenu import AccountLabel

    store = _Store(tmp_path)
    assert AccountLabel({"uids": {"genshin": GENSHIN_UID}}) == "HoYoLAB account"
    store.SetEnabled(LTUID, "zzz", uid=ZZZ_UID, baseAccount=ACCOUNT, nickname="Zelda")
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, nickname="ItsNirvash")
    assert AccountLabel(store.Load()[0]) == "ItsNirvash"
    store.SetDisabled(LTUID, "genshin")
    assert AccountLabel(store.Load()[0]) == "Zelda"
    store.SetName(LTUID, "Nirvash")
    assert AccountLabel(store.Load()[0]) == "Nirvash"


def test_AnAccountAddedWithANameKeepsIt(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT, name="Main")
    assert store.Load()[0]["name"] == "Main"


def test_LoggingInAgainRenewsTheTokenAndKeepsTheRest(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    store.RenewLogin(ACCOUNT)
    assert store.Load() == []
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT, name="Main")
    [before] = store.Load()
    store.RenewLogin({**ACCOUNT, "ltoken_v2": "invented-fresh"})
    assert store.Load() == [{**before, "ltoken_v2": "invented-fresh"}]


def test_TheFileNeverHoldsTheTokenInTheClear(tmp_path: Path) -> None:
    _Store(tmp_path).SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)

    assert ACCOUNT["ltoken_v2"].encode() not in (tmp_path / FILE_NAME).read_bytes()


def test_AFileThisUserCannotOpenReadsAsNoAccounts(tmp_path: Path) -> None:
    _Store(tmp_path).SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)

    def Refuse(_data: bytes) -> bytes:
        raise ValueError("not this user's")

    assert HoyolabAccounts(tmp_path, protect=_Seal, unprotect=Refuse).Read() == ([], False)


def test_OnlyAReadableFileVouchesForAnEmptyList(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    assert store.Read() == ([], False)
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)
    store.Delete(LTUID)
    assert store.Read() == ([], True)


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is Windows only")
def test_DpapiSealsAndOpensTheFileForThisUser(tmp_path: Path) -> None:
    HoyolabAccounts(tmp_path).SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)

    assert HoyolabAccounts(tmp_path).Load()[0]["ltoken_v2"] == ACCOUNT["ltoken_v2"]
    assert ACCOUNT["ltoken_v2"].encode() not in (tmp_path / FILE_NAME).read_bytes()


def test_DeleteRemovesOnlyThatAccount(tmp_path: Path) -> None:
    store = _Store(tmp_path)
    store.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)

    assert store.Delete("someone-else") is False
    assert store.Delete(LTUID) is True
    assert store.Load() == []


def test_PreviewShowsLinesForLiveGamesAndTheErrorForDeadOnes() -> None:
    hoyolab = FakeHoyolab(notes={"genshin": GenshinNote()},
                          cards={"genshin": {"nickname": "Tester", "level": 60, "region_name": "Europe"}})

    preview = PreviewAccount(ACCOUNT, hoyolab.Api())

    assert preview["genshin"]["header"] == "Tester Lv60 - Europe Server"
    assert preview["genshin"]["lines"] and (preview["genshin"]["error"] is None)
    assert preview["zzz"]["lines"] == []
    assert "invented failure" in preview["zzz"]["error"]


def test_AnAccountThatHidesItsNotesSaysSoPlainly() -> None:
    hidden = HoyolabApi(getJson=lambda _url, _params, _ltoken, _ltuid: {
        "retcode": 10102, "message": "Data is not public for the user", "data": None})

    with pytest.raises(RuntimeError) as refused:
        hidden.Note("genshin", GENSHIN_UID, ACCOUNT)

    assert str(refused.value) == ("This account's data is not public. Turn on Real-Time Notes in HoYoLAB "
                                  "(Battle Chronicle settings).")


def _WaitFor(condition, seconds=10.0):
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            raise TimeoutError("condition never became true")
        time.sleep(0.05)


def test_TheAgentSendsItsAccountsEveryChangeAndDeletingTheLastOne(liveServer, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("automaton_manager.agent.Agent.STATUS_SECONDS", FAST_POLL_SECONDS)
    clientStore = _Store(tmp_path / "client")
    clientStore.SetEnabled(LTUID, "genshin", uid=GENSHIN_UID, baseAccount=ACCOUNT)
    serverStore = AccountStore(tmp_path / "data")
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, accounts=clientStore)

    def ServerEnabled() -> list:
        return [account.get("enabled") for account in serverStore.Load()]

    async def Scenario():
        task = asyncio.create_task(agent.Run())
        await asyncio.to_thread(_WaitFor, lambda: ServerEnabled() == [["genshin"]])
        await asyncio.to_thread(clientStore.SetEnabled, LTUID, "zzz", ZZZ_UID)
        await asyncio.to_thread(_WaitFor, lambda: ServerEnabled() == [["genshin", "zzz"]])
        await asyncio.to_thread(clientStore.Delete, LTUID)
        await asyncio.to_thread(_WaitFor, lambda: ServerEnabled() == [])
        task.cancel()

    asyncio.run(Scenario())


def test_AListEmptiedOnPurposeReachesTheManagerAfterAnUnreadableOne(liveServer, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("automaton_manager.agent.Agent.STATUS_SECONDS", FAST_POLL_SECONDS)
    serverStore = AccountStore(tmp_path / "data")
    serverStore.MergeFromClient(FAKE_CLIENT_ID, [ACCOUNT])
    clientStore = _Store(tmp_path / "client")
    clientStore.path.parent.mkdir(parents=True)
    clientStore.path.write_bytes(b"unreadable")
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, accounts=clientStore)
    reads = []
    read = clientStore.Read
    monkeypatch.setattr(clientStore, "Read", lambda: reads.append(read()) or reads[-1])

    async def Scenario():
        task = asyncio.create_task(agent.Run())
        await asyncio.to_thread(_WaitFor, lambda: reads == [([], False)])
        await asyncio.to_thread(clientStore._Save, [])
        await asyncio.to_thread(_WaitFor, lambda: serverStore.Load() == [])
        task.cancel()

    asyncio.run(Scenario())
