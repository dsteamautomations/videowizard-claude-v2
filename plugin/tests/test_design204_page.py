"""design/204: the treatment answered on a page; the page file holds what the design asks of it. 8 Dec 2026: the page is served by the server
(`server/app/templates/approvals.html`); the guard's rules for the artifact tools are retired (test_approvals_tool.py)."""
from conftest import PLUGIN, run_hook

PAGE = PLUGIN.parent / 'server' / 'app' / 'templates' / 'approvals.html'   # 8 Dec 2026: the server serves the page; before: plugin/pages/decisions.html


def guard(tool, tool_input, cwd):
    code, _, err = run_hook('guard.py', {'tool_name': tool, 'tool_input': tool_input}, cwd, None)
    return code, err


def active(tmp_path):
    runs = tmp_path / 'runs'
    (runs / 'VW-3' / 'work' / 'page').mkdir(parents=True)
    (runs / '.active').write_text('VW-3')
    return runs / 'VW-3' / 'work' / 'page'


def test_the_page_file_holds_what_the_design_asks():
    html = PAGE.read_text(encoding='utf-8')
    assert html.lstrip().startswith('<!DOCTYPE html>') and '<body' in html and 'claude.use' not in html and 'window.claude' not in html   # 8 Dec 2026: a whole page the server sends; before: the content only, published to the Claude app
    for needed in ('fetch(BASE+path', "call('/data')", 'const MAX=2000', "setAttribute('maxlength','2000')", "'Undo'", 'Reopen', 'Changed as you asked', 'Send my answers',
                   'prefers-color-scheme: dark', 'textContent'):
        assert needed in html, needed
    assert 'innerHTML' not in html   # text only ever goes in as text


def test_the_page_draws_a_plan_gaps_shots_as_a_table_and_each_offered_way():
    """design/206: the plan on the page: a gap's shots as a table under their totals, a gap offered two ways with each way's shots, a number that jumps to its block."""
    html = PAGE.read_text(encoding='utf-8')
    for needed in ('function shots(cols,src)', "if(line.table) body.appendChild(shots(line.cols,line))", '(line.ways||[]).forEach', "' (advised)'", 'table.shots thead{display:none}',
                   "td.setAttribute('data-l'", 'scrollIntoView', "indexOf('way:')===0", "'Saved.'"):
        assert needed in html, needed
    # design/207: a gap's plain lines (`line.warnings`) are drawn above its shots, as text
    assert html.index("line.warnings.forEach(x=>ul.appendChild(el('li',null,x)))") < html.index('if(line.table) body.appendChild(shots(line.cols,line))') and 'Read before you answer' in html


def test_the_page_can_play_a_sample_of_every_motion_style_the_server_holds():
    """design/205: "Show me" beside the motion style; a style file added on the server needs its sample here."""
    html = PAGE.read_text(encoding='utf-8')
    names = sorted(p.stem for p in (PLUGIN.parent / 'server' / 'motion_styles').glob('*.md'))
    assert len(names) == 10 and all(f'.stage.m-{n}>' in html for n in names), names
    assert "'Show me: '+st.title" in html and 'a rough sample' in html and 'prefers-reduced-motion' in html


def test_the_list_of_differences_is_folded_unless_the_operator_asked_for_the_change():
    """SK, 16 Nov 2026: 'Changed since you last saw it' confused; it is a folded line now, open only for a change the operator asked for."""
    html = PAGE.read_text(encoding='utf-8')
    assert "el('details','changed')" in html and 'c.open=!!line.asked' in html and "el('summary'" in html


def test_the_page_draws_a_drawings_parts_and_sizes_and_a_materials_facts_in_plain_words():
    """design/209: a spec line: what it is drawn as, its parts, how they sit, the sizes to confirm as a table, one muted line each for what is
    already confirmed and what is not known, a remark where a size differs; a recorded one folded; the line's own question."""
    html = PAGE.read_text(encoding='utf-8')
    for needed in ('function spec(line)', 'if(line.spec) body.appendChild(spec(line));', "'Drawn as: '+s.drawn_as", "list('Parts',s.parts)", "list('How they sit',s.sits)",
                   "grid(['Part','Measure','Size','From'],s.sizes,'sizes')", "'Already confirmed: '+s.confirmed", "'Not known, so no figure is shown: '+s.unknown", 's.differs.forEach',
                   "el(rec?'details':'div','group')", 'What you approved', "body.appendChild(el('p','totals',line.ask))", "a.choice==='yes'", 'function grid(cols,rows,kind)',
                   'wrap.appendChild(grid(cols,src.table))'):
        assert needed in html, needed
    assert '.open=true' not in html[html.index('function spec(line)'):html.index('const KINDS=')]   # a recorded line's content is closed until the operator opens it


def test_the_world_of_the_film_is_grouped_under_one_heading_per_kind():
    """SK, 16 Nov 2026: 'Not shown' was repeated on every row. The page groups the world's rows under one heading each, with the rules listed
    under it; people, places and things are grouped by kind; the block is read, not answered."""
    html = PAGE.read_text(encoding='utf-8')
    for needed in ('function world(rows)', "if(line.key==='world') body.appendChild(world(line.rows)); else", "Person:'People'", "label==='The graphic style'",
                   "el('details','group')", "return ['t-open','To read']", 'For reading only: nothing to answer here.'):
        assert needed in html, needed
