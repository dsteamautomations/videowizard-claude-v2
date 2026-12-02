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
