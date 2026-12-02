"""VW-26, 2 Dec 2026 (SK: "A, B, C"): the Resolve open step. A: a project of the film's name that is open in Resolve no longer stops the import.
B: a Resolve that is not ready gives one plain line, never a raw internal error. C: nothing the tool says guesses the free edition."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import handoff as H            # noqa: E402
import resolve_bridge as R     # noqa: E402


class Project:
    def __init__(self, name):
        self.name = name

    def GetName(self):
        return self.name


class Manager:
    """Resolve's project manager as the tool meets it: the open project cannot be loaded again, a taken name cannot be created."""
    def __init__(self, stored=(), current=None, save=True):
        self.stored, self.current, self.save, self.saved = set(stored) | ({current} if current else set()), current, save, 0

    def GetCurrentProject(self):
        return Project(self.current) if self.current else None

    def SaveProject(self):
        self.saved += 1
        return self.save

    def LoadProject(self, name):
        if name not in self.stored or name == self.current:
            return None
        self.current = name
        return Project(name)

    def CreateProject(self, name):
        if name in self.stored:
            return None
        self.stored.add(name)
        self.current = name
        return Project(name)


def test_a_new_film_gets_a_project_of_its_name():
    pm = Manager()
    p, name = R.open_project(pm, 'VW-26')
    assert name == 'VW-26' and p.GetName() == 'VW-26' and pm.saved == 0   # nothing open: nothing to save


def test_a_closed_project_of_the_films_name_is_opened_again():
    pm = Manager(stored={'VW-26'}, current='Other film')
    p, name = R.open_project(pm, 'VW-26')
    assert name == 'VW-26' and pm.saved == 1   # the open project is saved before Resolve leaves it


def test_an_open_project_of_the_films_name_is_left_alone_and_a_new_one_is_made_beside_it():
    pm = Manager(current='VW-26')   # the editor's own import by hand, open in Resolve (VW-26, tries 2 and 3)
    p, name = R.open_project(pm, 'VW-26')
    assert name == 'VW-26 2' and p.GetName() == 'VW-26 2' and pm.saved == 1


def test_the_next_free_name_is_taken_and_a_closed_one_is_opened():
    pm = Manager(stored={'VW-26 2'}, current='VW-26')
    assert R.open_project(pm, 'VW-26')[1] == 'VW-26 2'          # closed: opened again, no third project
    pm = Manager(stored={'VW-26'}, current='VW-26 2')
    assert R.open_project(pm, 'VW-26')[1] == 'VW-26'            # the first one is closed now: it is the one opened


def test_a_save_that_fails_does_not_stop_the_step():
    pm = Manager(current='VW-26', save=False)
    assert R.open_project(pm, 'VW-26')[1] == 'VW-26 2'


def test_every_name_taken_is_a_plain_refusal_that_names_them():
    class Stuck(Manager):
        def LoadProject(self, name):
            return None

        def CreateProject(self, name):
            return None
    with pytest.raises(SystemExit) as e:
        R.open_project(Stuck(current='VW-26'), 'VW-26')
    assert 'VW-26' in str(e.value) and 'VW-26 9' in str(e.value) and 'Project Manager' in str(e.value)


def test_a_resolve_that_is_not_ready_is_said_in_plain_words():
    class NotReady:   # Resolve is starting, or shows a dialog: its functions are not there yet (VW-26, try 4)
        GetCurrentProject = None
    with pytest.raises(SystemExit) as e:
        R.open_project(NotReady(), 'VW-26')
    assert 'not ready' in str(e.value) and 'NoneType' not in str(e.value)
    with pytest.raises(SystemExit):
        R.open_project(None, 'VW-26')


def test_an_error_is_told_in_plain_words():
    assert R.plain(SystemExit('Resolve could not import VW-26.fcpxml.')) == 'Resolve could not import VW-26.fcpxml.'
    for raw in (TypeError("'NoneType' object is not callable"), AttributeError("'NoneType' object has no attribute 'GetMediaPool'")):
        assert R.plain(raw) == R.NOT_READY and 'NoneType' not in R.plain(raw)
    assert R.plain(RuntimeError('boom')) == 'Resolve gave an error (boom).'
    assert R.plain(ImportError('No module named DaVinciResolveScript')).startswith("Resolve's scripting files were not found")


def test_nothing_the_tool_says_guesses_the_free_edition():
    gb = 1024 ** 3
    words = [H.free_route_text('VW-26'), H.try_route_text(True), H.try_route_text(False), R.NOT_READY,
             H.check_words({'found': True, 'version': '21.1', 'edition': 'not named'}, gb, 10 * gb), R.refused(RuntimeError('x'), 'VW-26')]
    for w in words:
        assert 'free edition' not in w.lower() and 'free resolve' not in w.lower() and 'does not say studio' not in w.lower(), w
    assert 'External scripting using: Local' in R.refused(RuntimeError('x'), 'VW-26') and 'File > Import > Timeline' in R.refused(RuntimeError('x'), 'VW-26')


def test_a_readback_that_differs_leaves_the_operator_a_way_forward():
    """Review of 2 Dec 2026: the message ended on "Tell the builder." while open, confirm and final were all refused after it."""
    src = (Path(__file__).resolve().parents[1] / 'scripts' / 'vw.py').read_text(encoding='utf-8')
    said = src.split("Imported, but the readback differs from the plan in", 1)[1].split("if a.what == 'relink-check'", 1)[0]
    assert '`vw delivery resolve --close --note' in said and '`vw delivery confirm --quote' in said and 'next to Approved-film.mp4' in said and 'tell the builder what differs' in said


# ---------- the faults clear from the code (SK, 2 Dec 2026: "address the obvious issues"); none tried on a real Resolve ----------

class Stub:
    """An adapter for studio_import: the import works; one later step can fail."""
    project_name = 'VW-30'

    def __init__(self, fail=None, drp=True):
        self.fail, self.drp = fail, drp

    def project(self, name, timeline):
        return name

    def import_timeline(self, path, name):
        if self.fail == 'import':
            raise SystemExit('Resolve could not import VW-30.fcpxml.')

    def export_drt(self, path):
        if self.fail == 'drt':
            raise SystemExit('DRT export failed.')
        return path

    def export_project(self, path):
        return path if self.drp else None

    def readback(self):
        if self.fail == 'readback':
            raise TypeError("'NoneType' object is not callable")
        return []

    def check(self):
        return {'resolve': 'stub'}


MANIFEST = {'timeline': {'fps': 25, 'width': 1920, 'height': 1080}, 'resolve_events': [], 'narration_pieces': []}


def test_an_import_that_fails_is_still_said_as_not_taken():
    with pytest.raises(SystemExit) as e:
        R.studio_import(Stub(fail='import'), '/x/edit', MANIFEST, 'VW-30')
    assert not isinstance(e.value, R.AfterImport) and R.refused(e.value, 'VW-30').startswith('Resolve did not take the import by scripting.')


@pytest.mark.parametrize('fail', ['drt', 'readback'])
def test_a_failure_after_the_import_says_the_timeline_is_in_resolve_and_never_to_import_again(fail):
    with pytest.raises(R.AfterImport) as e:
        R.studio_import(Stub(fail=fail), '/x/edit', MANIFEST, 'VW-30')
    said = R.refused(e.value, 'VW-30')
    assert 'did not take the import' not in said and 'File > Import > Timeline' not in said
    for part in ('The timeline is in Resolve, in the project `VW-30`', 'Do not import it again', 'next to Approved-film.mp4', '`vw delivery confirm --quote'):
        assert part in said, part
    assert 'NoneType' not in said


def test_a_project_file_that_resolve_did_not_export_is_not_claimed():
    assert R.studio_import(Stub(drp=False), '/x/edit', MANIFEST, 'VW-30')['drp'] is None
    assert R.studio_import(Stub(), '/x/edit', MANIFEST, 'VW-30')['drp']
    src = (Path(__file__).resolve().parents[1] / 'scripts' / 'vw.py').read_text(encoding='utf-8')
    assert "'.drp and .drt in Timeline/.' if report.get('drp') else '.drt in Timeline/; Resolve did not export the project file (.drp), and the hand-over goes on without it.'" in src
    assert 'if not self.pm.ExportProject(' in (Path(__file__).resolve().parents[1] / 'scripts' / 'resolve_bridge.py').read_text(encoding='utf-8')


def test_scripting_files_that_do_not_load_say_why():
    said = R.plain(ImportError('DLL load failed while importing fusionscript'))
    assert 'were not found or could not be loaded' in said and 'DLL load failed' in said and 'RESOLVE_SCRIPT_API' in said


def test_the_scripting_files_are_looked_for_in_every_known_place():
    got = R.module_folders({'RESOLVE_SCRIPT_API': '/custom/Scripting'})
    assert got[0] == '/custom/Scripting/Modules'
    for want in ('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules',
                 '/Applications/DaVinci Resolve Studio.app/Contents/Resources/Developer/Scripting/Modules',
                 '/Applications/DaVinci Resolve.app/Contents/Resources/Developer/Scripting/Modules',
                 'C:/ProgramData/Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting/Modules'):
        assert want in got, want
    assert len(R.module_folders({})) == len(got) - 1


def test_resolve_on_a_mac_is_found_in_the_app_store_places_too(tmp_path):
    assert H.MAC_APPS == ('/Applications/DaVinci Resolve/DaVinci Resolve.app', '/Applications/DaVinci Resolve Studio.app', '/Applications/DaVinci Resolve.app')
    import plistlib
    app = tmp_path / 'DaVinci Resolve Studio.app'
    (app / 'Contents').mkdir(parents=True)
    (app / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleName': 'DaVinci Resolve Studio', 'CFBundleShortVersionString': '21.0.1'}))
    plist = H._mac_plist((str(tmp_path / 'missing.app'), str(app)))
    assert H.find_resolve('Darwin', plist=plist) == {'found': True, 'version': '21.0.1', 'edition': 'studio'}
    assert H._mac_plist((str(tmp_path / 'missing.app'),)) is None


def test_a_relinked_original_in_another_folder_matches_its_cut_by_name():
    ev = [{'file': 'Media/Camera/A001_C003.mp4', 'record_in_frame': 0, 'record_out_frame': 50, 'source_in_frame': 10, 'source_out_frame': 60}]
    cut = {'lane': 1, 'record_in': 0, 'record_out': 50, 'source_in': 10, 'source_out': 60}
    assert H.compare([{**cut, 'file': 'D:\\Shoot\\Day 2\\A001_C003.mp4'}], ev, []) == []
    assert H.compare([{**cut, 'file': '/Volumes/Cam/Day 2/A001_C003.mp4'}], ev, []) == []
    assert H.compare([{**cut, 'file': 'C:/runs/VW-30/edit/Media/Camera/A001_C003.mp4'}], ev, []) == []          # the copy, as before
    assert [d['field'] for d in H.compare([{**cut, 'file': '/Volumes/Cam/A001_C004.mp4'}], ev, [])] == ['file']  # another file is still a difference


def test_originals_without_a_relink_list_is_said_plainly_and_a_second_project_is_explained():
    src = (Path(__file__).resolve().parents[1] / 'scripts' / 'vw.py').read_text(encoding='utf-8')
    assert "has no Relink-list.csv" in src and "Run `vw delivery download` again, or run `vw delivery open` without --originals" in src
    assert "(the editor's own, or the one an earlier try of this step left open)" in src
