"""Documented REST adapters. Submission is never retried by this module."""
import base64
import http.client
import ipaddress
import json
import re
import socket
import ssl
from urllib.parse import urlsplit
import httpx
from .config import settings
from .errors import Problem

GOOGLE='https://generativelanguage.googleapis.com/v1beta/interactions'
MAX_VIDEO=200*1024*1024


def motion_text(snapshot):
    """design/84: the library's Omni house shape (fact sheet B1, B2, B7, B9): the frame tags first, the motion brief, the continuity line,
    one unbroken shot (Omni cuts to several shots by default), no dialogue or music, the pictures' roles in plain words, the length last."""
    two=bool(snapshot.get('end_image'))
    prompt='[# Sources <FIRST_FRAME>@Image1'+(' <LAST_FRAME>@Image2' if two else '')+']\n'
    prompt+=snapshot['motion_prompt']
    if (snapshot.get('prompt_version') or 1)>=2:   # design/128 T1, T2 (a record without prompt_version is read as 1: today's text)
        tl=snapshot.get('timeline') or []
        if tl:
            prompt+='\nThe events happen in this order and at these times:'
            for b in tl:prompt+=f"\n{b['start_s']:.1f}–{b['end_s']:.1f} s: {b['name']}: {b['action']}"+(f"; {b['result']}" if b.get('result') else '')+'.'
            if snapshot['duration_seconds']>max(b['end_s'] for b in tl)+0.05:prompt+=f"\nThen hold until {snapshot['duration_seconds']} s."
        if snapshot.get('end_state'):prompt+='\nBy the end and until the last frame: '+'; '.join(snapshot['end_state'])+'; each stays where it is, in plain view.'
    if (snapshot.get('ambient') or '').strip() and not re.match(r'\s*still\b',snapshot['ambient'],re.I):prompt+='\nThroughout the shot the surroundings stay alive: '+snapshot['ambient'].strip().rstrip('.')+'.'   # design/101 M3; a `still:` line asks for nothing
    prompt+='\nNatural, unhurried motion; no sudden, exaggerated or floating movement.'   # design/102 B3: how things move, not how much
    prompt+='\nSubject reconciliation:\n'+json.dumps(snapshot['subject_reconciliation'],ensure_ascii=False)
    prompt+='\nContinuity: '+(snapshot.get('continuity_notes') or '')
    for l in snapshot.get('person_lines') or []:prompt+='\n'+l   # design/111 F16: the fixed layer and the scene's colours
    if 'camera_move' in snapshot:prompt+='\nCamera: '+((snapshot['camera_move'] or '').strip().rstrip('.')+'; nothing else about the frame changes' if (snapshot['camera_move'] or '').strip() else 'locked off on a tripod; the frame does not move, drift, zoom or slide')+'.'   # design/112 S4
    for l in (snapshot.get('gaze_lines') or [])+(snapshot.get('heading_lines') or [])+(snapshot.get('tool_lines') or [])+([snapshot['fixed_line']] if snapshot.get('fixed_line') else []):prompt+='\n'+l   # design/110 F5, F6; design/111 F7, F8
    if (snapshot.get('light') or '').strip():prompt+='\nThe light does not change: '+snapshot['light'].strip().rstrip('.')+'.'   # design/103 A1
    prompt+='\nIn a single unbroken scene, one continuous shot, no scene cuts, no jump cuts. No dialogue. No music. No captions or overlay text.'
    prompt+='\nUse Image1 as the starting frame'+(' and Image2 as the final frame; the transition follows the action above' if two else '')+'. Preserve the depicted identities.'
    return prompt+f'\n{snapshot["duration_seconds"]}s'


def configured(provider):
    if provider=='higgsfield':   # design/35 Old ways 7
        from .video_generators import KLING_SEEDANCE_RETIRED
        raise Problem(410,'RETIRED',KLING_SEEDANCE_RETIRED)
    if provider!='google':raise ValueError('Unknown video provider.')
    from . import keys as _keys
    idx,key=next(iter(_keys.each('gemini',settings())),(None,''))   # design/114: the next key of the pool
    key=key.strip()
    configured.last_index=idx
    if not key or any(ord(c)<33 or ord(c)>126 for c in key):
        raise Problem(503,'VIDEO_CONFIGURATION','Configure the selected provider key on the backend/worker. No automatic provider fallback.')
    return key


def transfer(url,method='GET',data=None,headers=None,limit=MAX_VIDEO):
    """HTTPS storage transfer pinned to a validated public IP, with no redirects or API key."""
    target=urlsplit(url)
    if target.scheme!='https' or not target.hostname or target.username or target.password or target.port not in (None,443):
        raise ValueError('Invalid provider storage URL.')
    addresses=socket.getaddrinfo(target.hostname,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Provider storage must resolve to a public address.')
    address=addresses[0][4][0]
    connection=http.client.HTTPSConnection(target.hostname,timeout=60,context=ssl.create_default_context())
    connection.sock=connection._context.wrap_socket(socket.create_connection((address,443),timeout=60),server_hostname=target.hostname)
    try:
        connection.request(method,target.path+('?' + target.query if target.query else ''),body=data,headers=headers or {})
        response=connection.getresponse()
        if not 200<=response.status<300:raise ValueError('Provider storage transfer failed; recover the same output.')
        raw=response.read(limit+1)
        if len(raw)>limit:raise ValueError('Provider output exceeds the storage limit.')
        return raw
    finally:connection.close()


def pool_keys():
    from . import keys as _keys
    return _keys.pool('gemini',settings())


def provider_message(result):
    """design/223 (R3): what the provider said of a call it ended as failed: its error's code or status and message; '' when it gave none."""
    e=(result or {}).get('error')
    if isinstance(e,dict):return ': '.join(str(x) for x in (e.get('status') or e.get('code'),e.get('message')) if x)[:600]
    return ' '.join(str(e).split())[:600] if e else ''


class Provider:
    def __init__(self,name,key_index=None):
        # hotfix (SK, 21 Nov 2026): `key_index`, the key that sent a take: every later call of that take uses it (only that key can read the take).
        # Without it, or when the pool no longer has that number: the next key of the pool, as before.
        self.name=name
        keys=pool_keys() if isinstance(key_index,int) and not isinstance(key_index,bool) else []
        if keys and 0<=key_index<len(keys):self.key,self.key_index=keys[key_index],key_index
        else:self.key=configured(name);self.key_index=getattr(configured,'last_index',None)

    def request(self,method,url,body=None,identity=None,paid=False):
        headers={'x-goog-api-key':self.key,'Api-Revision':'2026-05-20'}
        try:
            with httpx.stream(method,url,json=body,headers=headers,timeout=60,follow_redirects=False) as response:
                if not response.is_success:
                    try:said=' '.join(response.read().decode('utf-8','replace').split())[:600]   # design/223 (R3): what the provider answered, kept and shown; it never holds a key
                    except Exception:said=''
                    if self.key_index is not None and response.status_code in (429,401,403):   # design/114: the key cools; the next attempt takes another
                        from . import keys as _keys;_keys.cool('gemini',self.key_index,_keys.reason_of(response.status_code))
                    code='VIDEO_REJECTED' if paid and 400<=response.status_code<500 and response.status_code!=408 else 'VIDEO_UNKNOWN' if paid else 'VIDEO_PROVIDER'   # SK, 9 Dec 2026 (design/35 row 577, live with 0.145.0): a 429 is the provider's refusal (older way: filed as unknown, the take stood open for good)
                    raise Problem(502,code,'Provider request was not accepted or could not be confirmed. Review this saved attempt; no automatic resubmission.',http_status=response.status_code,provider_message=said)
                raw=bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw)>MAX_VIDEO*4//3+4*1024*1024:raise ValueError('Provider response exceeds the bounded size.')
                return json.loads(raw) if raw else {}
        except (httpx.RequestError,ValueError):
            raise Problem(502,'VIDEO_UNKNOWN' if paid else 'VIDEO_PROVIDER','Provider response was interrupted or invalid. Recover this attempt without regenerating.') from None

    def upload(self,data,mime='video/mp4'):
        """Integration step D: a guide video to Google's Files API on this provider's own key (two requests, then the wait while it is processed); returns the
        file's uri. Nothing is charged for an upload. A 429 here is the provider's spend cap or rate limit: named as such, never retried."""
        import time
        base,headers='https://generativelanguage.googleapis.com',{'x-goog-api-key':self.key}
        def cooled(r):
            if self.key_index is not None and r.status_code in (429,401,403):
                from . import keys as _keys;_keys.cool('gemini',self.key_index,_keys.reason_of(r.status_code))
            if r.status_code==429:raise Problem(502,'VIDEO_PROVIDER',"The provider answered 429 at the guide's upload: its spend cap or rate limit is reached. Nothing was charged and nothing was sent; the work stops here until the cap is raised.")
            raise Problem(502,'VIDEO_PROVIDER',f"The guide could not be uploaded to the provider (HTTP {r.status_code}). Nothing was charged; no take was made.")
        try:
            r=httpx.post(base+'/upload/v1beta/files',json={'file':{'display_name':'guide'}},headers={**headers,'X-Goog-Upload-Protocol':'resumable','X-Goog-Upload-Command':'start',
                'X-Goog-Upload-Header-Content-Length':str(len(data)),'X-Goog-Upload-Header-Content-Type':mime},timeout=60)
            url=r.headers.get('x-goog-upload-url')
            if not r.is_success or not url:cooled(r)
            r=httpx.post(url,content=data,headers={**headers,'X-Goog-Upload-Offset':'0','X-Goog-Upload-Command':'upload, finalize'},timeout=300)
            if not r.is_success:cooled(r)
            f=r.json()['file']
            for _ in range(100):
                if f.get('state')!='PROCESSING':break
                time.sleep(3)
                r=httpx.get(base+'/v1beta/'+f['name'],headers=headers,timeout=60)
                if not r.is_success:cooled(r)
                f=r.json()
            if f.get('state')!='ACTIVE' or not f.get('uri'):raise Problem(502,'VIDEO_PROVIDER',f"The guide's upload did not finish (state {f.get('state')}). Nothing was charged; no take was made.")
            return f['uri']
        except (httpx.RequestError,ValueError,KeyError):
            raise Problem(502,'VIDEO_PROVIDER',"The guide's upload was interrupted. Nothing was charged; no take was made.") from None

    def build(self,snapshot,store):
        if snapshot.get('kind') in ('edit','remake'):   # design/223 (SK, 22 Nov 2026): a version of a take. An edit: the whole video and the words, no task; design/230 (23 Dec 2026): with the pictures it carries (the final version: the take's start picture)
            # (the request of the trial's `oe_edit.py`). A remake: the clip, the pictures and the words, task `reference_to_video` (`oe_ref3.py`). The same length as the take.
            from . import corrections
            remake=snapshot['kind']=='remake'
            video=corrections.clip(store,snapshot) if remake else store.get(snapshot['source']['key'])
            images=[{'type':'image','mime_type':p['mime_type'],'data':base64.b64encode(store.get(p['key'])).decode()} for p in (snapshot.get('pictures') or [])]
            return {'model':snapshot['model'],'background':True,'store':True,
                'input':[{'type':'video','uri':self.upload(video)}]+images+[{'type':'text','text':snapshot['effective_prompt']}],
                **({'generation_config':{'video_config':{'task':'reference_to_video'}}} if remake else {}),
                'response_format':{'type':'video','aspect_ratio':snapshot['aspect_ratio'],'resolution':snapshot['resolution'],'duration':f"{int(snapshot['duration_seconds'])}s"}}
        if snapshot.get('guide') and not (snapshot.get('camera_move') or '').strip():   # integration step D (a take with the operator's camera move, 2 Dec 2026, goes below: the still and the words, no layout video): the guide first, then the still, then the words; the length in the request, equal to the guide's
            still=snapshot['start_image']
            return {'model':snapshot['model'],'background':True,'store':True,
                'input':[{'type':'video','uri':self.upload(store.get(snapshot['guide']['key']))},
                         {'type':'image','mime_type':still['mime_type'],'data':base64.b64encode(store.get(still['key'])).decode()},
                         {'type':'text','text':snapshot['effective_prompt']}],
                'response_format':{'type':'video','aspect_ratio':snapshot['aspect_ratio'],'resolution':snapshot['resolution'],'duration':f"{int(snapshot['duration_seconds'])}s"}}
        images=[snapshot[k] for k in ('start_image','end_image') if snapshot.get(k)]
        prompt=snapshot.get('effective_prompt') or motion_text(snapshot)
        return {'model':snapshot['model'],'background':True,'store':True,
            'input':[{'type':'image','mime_type':i['mime_type'],'data':base64.b64encode(store.get(i['key'])).decode()} for i in images]+[{'type':'text','text':prompt}],
            'response_format':{'type':'video','aspect_ratio':snapshot['aspect_ratio'],'resolution':snapshot['resolution'],
                **({'duration':f"{int(snapshot['duration_seconds'])}s"} if snapshot.get('kind')=='mascot' or snapshot.get('guide') else {})}}   # a mascot clip (1 Dec 2026) is six seconds; a film's own first take is sent as before

    def submit(self,body,identity):
        return self.request('POST',GOOGLE,body,identity,paid=True)

    def identity(self,result):
        value=result['id']
        if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,2048}',value):raise ValueError('Invalid provider identity.')
        return value

    def poll(self,identity):
        """The take's state. hotfix (SK, 21 Nov 2026): only the key that sent a take can read it; another key answers 404. On a 404 the take is
        looked for once with each other key of the pool (free requests), and the key that finds it is kept; when none does, the first error stands.
        (Until then every call took the next key of the pool: a finished take waited up to two hours for the right one to come up.)"""
        self.identity({'id':identity})
        try:return self.request('GET',GOOGLE+'/'+identity)
        except Problem as first:
            if first.extra.get('http_status')!=404:raise
            mine=(self.key,self.key_index)
            for index,key in enumerate(pool_keys()):
                if key==mine[0]:continue
                self.key,self.key_index=key,index
                try:return self.request('GET',GOOGLE+'/'+identity)
                except Problem as exc:
                    if exc.extra.get('http_status')!=404:break
            self.key,self.key_index=mine
            raise first

    def cancel(self,identity):
        self.identity({'id':identity})
        return self.request('POST',GOOGLE+'/'+identity+'/cancel')

    def state(self,result):
        state=result.get('status')
        if state in ('completed','failed','nsfw','canceled','cancelled'):return state
        if state in ('in_progress','queued','pending','processing'):return 'in_progress'
        raise ValueError('Unrecognized provider status; inspect the retained receipt.')

    def output(self,result):
        videos=[c for s in result.get('steps',[]) if s.get('type')=='model_output' for c in s.get('content',[]) if c.get('type')=='video']
        if len(videos)!=1 or videos[0].get('mime_type') not in ('video/mp4',None):raise ValueError('Expected one MP4 video output.')
        # GET interactions currently returns inline content, including URI-mode creations.
        raw=base64.b64decode(videos[0]['data'],validate=True)
        if not raw or len(raw)>MAX_VIDEO:raise ValueError('Empty or oversized video output.')
        if raw[4:8]!=b'ftyp':raise ValueError('The video output is not an MP4 file.')   # defect 42: since 31 Oct the provider may leave mime_type out; the file itself says MP4
        return raw
