"""design/233 (SK, 28 Dec 2026): the guidebook version without the lines that asked for things nobody worded (a count of objects, a count of
imperfections that is never zero, movement around the action, a foreground on every still). Copies the 2 Nov version, changes the sentences below
(each found once) and writes MANIFEST.json with the fingerprint. A film keeps the version it began with (`session['library_version']`).
Run once: python scripts/d233_library.py. The folder is named by the date and the fingerprint's first 12 characters."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'server' / 'library'
OLD = LIB / 'vwlib-2026-11-02-059255a96ede'
STATUS = 'videowizard, design/233: scene dressing is proposed per film, not asked for by rule (2026-12-28)'
EDITS = {
    'library/playbooks/video-clip.md': [
        ('2. **Around it:** one or two things that move on their own (steam, dust, fabric, leaves, a passing figure in the background).\n3. **What stays:**', '2. **What stays:**')],
    'VW-MAP.md': [('4. The ambient life, when the shot has it.\n5. "Natural', '4. "Natural')],
    'library/video/models/gemini-omni-1-1/FACT-SHEET.md': [
        ("the subject's one action with one physical detail, then one or two movements in the surroundings.", "the subject's one action with one physical detail.")],
    'library/RULEBOOK.md': [
        ('five to twelve named objects and surfaces for a scene, two to four light and material facts', 'the objects and surfaces the brief names, two to four light and material facts'),
        ('Name three imperfections and where they sit ("pores across the nose", "two flyaways above the crown", "a scuffed skirting board behind").',
         'Name where real texture sits on the subject ("pores across the nose", "two flyaways above the crown").')],
    'library/models/gpt-image/FACT-SHEET.md': [
        ('- Concrete nouns beat adjectives: roughly 5 to 12 named objects and surfaces, 2 to 4 facts about light and material',
         '- Concrete nouns beat adjectives; 2 to 4 facts about light and material')],
    'library/00-method/de-slop.md': [
        ('| Background | saturated, tidy, gradient | muted, cluttered, one named colour |', '| Background | saturated, gradient | muted, one named colour |'),
        ('- surroundings: "scuffed skirting board behind the subject, uneven paint on the wall"\n', ''),
        ('Match the footage, but never set the count to zero.', 'Match the footage.'),
        ('- At least three located imperfections, each with a place.', '- Real texture on skin, hair and fabric is located, each with a place.')],
    'library/playbooks/video-frame.md': [
        ('Fill it before writing the prompt; an empty field is missing direction.', 'Fill it before writing the prompt; a field the shot does not need stays empty.'),
        ('| Depth | foreground (frames the shot, puts the viewer inside); midground (the subject and the act); background (the place and what is at stake) |',
         '| Depth | midground (the subject and the act); background (the place and what is at stake); a foreground only when the brief or the plan names one |'),
        ('Then the subject, the anchor, the three depth layers, and the beat', 'Then the subject, the anchor, the depth layers the card names, and the beat')],
}


def main():
    old = json.loads((OLD / 'MANIFEST.json').read_text(encoding='utf-8'))
    tmp = LIB / 'vwlib-new'
    if tmp.exists():
        shutil.rmtree(tmp)
    shutil.copytree(OLD, tmp)
    (tmp / 'MANIFEST.json').unlink()
    assert set(EDITS) <= {e['path'] for e in old['files']}, sorted(set(EDITS) - {e['path'] for e in old['files']})
    for rel, pairs in EDITS.items():
        text = (tmp / rel).read_bytes().decode('utf-8')
        for a, b in pairs:
            assert text.count(a) == 1, f'{rel}: found {text.count(a)} times: {a[:60]}'
            text = text.replace(a, b)
        (tmp / rel).write_bytes(text.encode('utf-8'))
    files = []
    for entry in old['files']:
        data = (tmp / entry['path']).read_bytes()
        files.append({**entry, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), **({'status': STATUS} if entry['path'] in EDITS else {})})
    files.sort(key=lambda f: f['path'])
    fp = hashlib.sha256(b''.join(f"{f['path']}".encode() + b'\0' + f['sha256'].encode() + b'\n' for f in files)).hexdigest()
    name = f'vwlib-2026-12-28-{fp[:12]}'
    manifest = {'version': name, 'created': '2026-12-28', 'library_master': old['library_master'], 'fingerprint_sha256': fp, 'fingerprint_rule': old['fingerprint_rule'],
                'note': ('design/233 (SK, 28 Dec 2026): the lines that asked for things nobody worded are gone: a count of named objects, three imperfections with '
                         '"never zero", movement around the action in a motion brief, a foreground on every still. Real texture on skin, hair and fabric stays. '
                         f'Copied from {OLD.name}.'), 'files': files}
    (tmp / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    final = LIB / name
    if final.exists():
        shutil.rmtree(final)
    tmp.rename(final)
    print(name, len(files), 'files;', len(EDITS), 'changed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
