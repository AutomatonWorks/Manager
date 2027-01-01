from automaton_manager.desktop import UnpackedFolders


def _Unpack(tempDir, name, package="automaton_manager"):
    folder = tempDir / name
    (folder / package).mkdir(parents=True)
    (folder / package / "module.pyd").write_bytes(b"code")
    return folder


def _Remove(tempDir, processes=()):
    UnpackedFolders.RemoveAbandoned(tempDir, lambda: list(processes))


def test_AFolderWhoseLauncherIsGoneIsRemoved(tmp_path):
    folder = _Unpack(tmp_path, "_MEI00005b6c2")
    _Remove(tmp_path, [(4, 0, "System")])
    assert not folder.exists()


def test_AFolderOfARunningLauncherStays(tmp_path):
    folder = _Unpack(tmp_path, "_MEI00005b6c2")
    _Remove(tmp_path, [(0x5B6C, 4, "AutomatonManager.exe")])
    assert (folder / "automaton_manager" / "module.pyd").exists()


def test_AFolderStaysWhileTheAppOutlivesItsLauncher(tmp_path):
    folder = _Unpack(tmp_path, "_MEI00005b6c2")
    _Remove(tmp_path, [(26848, 0x5B6C, "AutomatonManager.exe")])
    assert (folder / "automaton_manager" / "module.pyd").exists()


def test_FoldersOfOtherProgramsStay(tmp_path):
    otherExe = _Unpack(tmp_path, "_MEI0000a4dc2", package="other_program")
    otherName = _Unpack(tmp_path, "_MEIbackup")
    _Remove(tmp_path)
    assert otherExe.exists()
    assert otherName.exists()
