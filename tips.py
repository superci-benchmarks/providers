#!/usr/bin/env python3
"""tips.py APP TIP [--rounds=3] [--at=DIR] [--dry]      tips.py --list | --matrix | --files=DIR

One Dockerfile tip at a time, on one app, on one machine: the plain Dockerfile and the same one with only
this tip, in turns. For each it takes
  first    seconds of the first build with nothing kept, as on a CI machine (it fetches the base image too)
  rebuild  seconds of the build after one line of the app has changed (what the first build left is kept)
  disk     MB the image takes, layer by layer        download  MB a server fetches (compressed)
  known    known security holes in it, all and high or critical (Trivy)
  answers  ms from `docker run` to the first answer, and the memory it then has: a tip that breaks the app is told
  rps      answers a second to eight at a time (ab), so that a small image that is slow is told too
  keeps    Next.js alone: HIT if it could keep an image it made smaller, MISS if it may not write to its own cache
Prints one letter and JSON a line: S a build, I an image, M the machine."""
import json,os,re,shutil,struct,subprocess,sys,time,zlib
a=[x for x in sys.argv[1:] if not x.startswith('--')]; o=dict((x[2:]+'=1').split('=')[:2] for x in sys.argv[1:] if x.startswith('--'))
NODE,PY,GO='node:26','python:3.14','golang:1.27'
MIRROR=os.environ.get('MIRROR','')           # e.g. mirror.gcr.io/library/ , when Docker Hub does not want to
UV='ghcr.io/astral-sh/uv:0.14'
# ---- the apps ------------------------------------------------------------------------------------
def write(d,**f):
    for k,v in f.items(): p=os.path.join(d,k); os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'w').write(v)
def sh(c,cwd=None,limit=1200,quiet=True):
    p=subprocess.run(['bash','-eo','pipefail','-c',c],cwd=cwd,capture_output=True,text=True,timeout=limit)
    if p.returncode and quiet: raise SystemExit(f'failed: {c[:200]}\n{p.stdout[-1500:]}{p.stderr[-2500:]}')
    return p.stdout
def next_app(d):
    sh(f'npx --yes create-next-app@16.5.3 {d} --ts --tailwind --eslint --app --src-dir --use-npm --yes --skip-install --disable-git && cd {d} && npm install --package-lock-only --no-audit --no-fund')
    part=lambda k,v: struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v))                       # (a picture of 128 × 128, for Next.js to make smaller)
    open(d+'/public/p.png','wb').write(b'\x89PNG\r\n\x1a\n'+part(b'IHDR',struct.pack('>IIBBBBB',128,128,8,2,0,0,0))+part(b'IDAT',zlib.compress(b''.join(b'\0'+bytes(c for x in range(128) for c in (2*x,2*y,128)) for y in range(128))))+part(b'IEND',b''))
def fastapi_app(d):
    write(d,**{'requirements.in':'fastapi==0.168.4\nuvicorn[standard]==0.58.0\nsqlalchemy==2.1.10\npsycopg[binary]==3.3.11\npandas==3.1.2\npillow==13.0.0\nhttpx==0.29.0\npydantic-settings==2.16.4\n',
     'main.py':'''from fastapi import FastAPI\nfrom sqlalchemy import create_engine, text\nimport pandas as pd\nfrom PIL import Image\n\napp = FastAPI()\nengine = create_engine("sqlite://")\n\n\n@app.get("/")\ndef home():\n    with engine.connect() as c:\n        rows = pd.read_sql(text("select 1 as one, 2 as two"), c)\n    return {"rows": rows.to_dict("records"), "pixels": Image.new("RGB", (8, 8)).size}\n'''})
    # (The whole tree is written down once, so that every build has the same packages.)
    sh(f'cd {d} && docker run --rm -v "$PWD":/w -w /w {UV}-python3.14-trixie-slim uv pip compile requirements.in -o requirements.txt -q',quiet=True)
def go_app(d): sh(f'git clone -q --depth 1 --branch v0.40.6 https://github.com/pocketbase/pocketbase {d} && rm -rf {d}/.git/hooks')
APPS={
 'next':dict(make=next_app,port=3000,at='/',keeps='/_next/image?url=%2Fp.png&w=64&q=75',change='src/app/page.tsx',line='// one more line\n',what='a Next.js app, as create-next-app makes it',
  plain=f'FROM {NODE}\nWORKDIR /app\nCOPY . .\nRUN npm install\nRUN npm run build\nEXPOSE 3000\nCMD ["npm", "start"]\n'),
 'fastapi':dict(make=fastapi_app,port=8000,at='/',change='main.py',line='# one more line\n',what='a FastAPI app with pandas, SQLAlchemy and Pillow',
  plain=f'FROM {PY}\nWORKDIR /app\nCOPY . .\nRUN pip install -r requirements.txt\nEXPOSE 8000\nCMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]\n'),
 'go':dict(make=go_app,port=8090,at='/api/health',change='examples/base/main.go',line='// one more line\n',what='PocketBase, a Go server',
  plain=f'FROM {GO}\nWORKDIR /src\nCOPY . .\nRUN go build -o /server ./examples/base\nEXPOSE 8090\nCMD ["/server", "serve", "--http=0.0.0.0:8090"]\n')}
def r(s,*p):
    for x,y in p:
        assert s.count(x)==1,(x,s); s=s.replace(x,y)
    return s
N,P,G=(APPS[k]['plain'] for k in ('next','fastapi','go'))
B='# syntax=docker/dockerfile:1\n'
STAND='sed -i.bak "s/const nextConfig: NextConfig = {/&\\n  output: \\"standalone\\",/" next.config.ts && rm next.config.ts.bak && grep -q standalone next.config.ts'
def standalone(base,cmd='["node", "server.js"]',build=NODE,inst='COPY . .\nRUN npm install\n',own='',b2='RUN npm run build\n'):
    # (own: the server writes to .next/cache while it runs, so as another user than root the copied files have to be that user's.)
    return f'{B}FROM {build} AS build\nWORKDIR /app\n{inst}{b2}\nFROM {base}\nWORKDIR /app\nCOPY {own}--from=build /app/.next/standalone ./\nCOPY {own}--from=build /app/.next/static ./.next/static\nCOPY {own}--from=build /app/public ./public\nENV HOSTNAME=0.0.0.0\nEXPOSE 3000\nCMD {cmd}\n'
DISTRO=r(G,(f'FROM {GO}',f'FROM {GO} AS build'),('RUN go build','RUN CGO_ENABLED=0 go build'),('EXPOSE','\nFROM gcr.io/distroless/static-debian13\nCOPY --from=build /server /server\nEXPOSE'))
IGN={'next':'node_modules\n.next\n.git\n','go':'.git\nui/node_modules\n','fastapi':'.git\n__pycache__\n.venv\n'}
# ---- the tips: (what one is told, the Dockerfile with it, what else is needed) -------------------------
T={'next':{
 'lockfile-first':('Copy the lockfile first, then the code',r(N,('COPY . .\nRUN npm install\n','COPY package*.json ./\nRUN npm install\nCOPY . .\n')),{}),
 'dockerignore':('.dockerignore for node_modules, .next and .git',N,dict(dev=1,ignore=IGN['next'])),
 'slim':('The slim base image',r(N,(NODE,NODE+'-slim')),{}),
 'alpine':('The Alpine base image',r(N,(NODE,NODE+'-alpine')),{}),
 'npm-ci':('npm ci in place of npm install',r(N,('npm install','npm ci')),{}),
 'cache-npm':('A cache mount for npm',B+r(N,('RUN npm install','RUN --mount=type=cache,target=/root/.npm npm install')),{}),
 'cache-next':('A cache mount for .next/cache',B+r(N,('RUN npm run build','RUN --mount=type=cache,target=/app/.next/cache npm run build')),{}),
 'clean-same-run':('Clear npm\'s cache in the same RUN',r(N,('RUN npm install','RUN npm install && npm cache clean --force')),{}),
 'clean-later-run':('Clear npm\'s cache in a later RUN',r(N,('RUN npm run build','RUN npm cache clean --force\nRUN npm run build')),{}),
 'prune-later-run':('npm prune --omit=dev at the end',r(N,('RUN npm run build','RUN npm run build\nRUN npm prune --omit=dev')),{}),
 'one-run':('Join the RUN lines with &&',r(N,('RUN npm install\nRUN npm run build','RUN npm install && npm run build')),{}),
 'chown-later':('RUN chown -R node /app, USER node',r(N,('EXPOSE','RUN chown -R node:node /app\nUSER node\nEXPOSE')),{}),
 'copy-chown':('USER node first, COPY --chown',r(N,('COPY . .\n','RUN chown node:node /app\nUSER node\nCOPY --chown=node:node . .\n')),{}),
 'copy-link':('COPY --link',B+r(N,('COPY . .','COPY --link . .')),{}),
 'two-stages':('Two stages: build, then slim with what runs',f'FROM {NODE} AS build\nWORKDIR /app\nCOPY . .\nRUN npm install\nRUN npm run build\nRUN npm prune --omit=dev\n\nFROM {NODE}-slim\nWORKDIR /app\nCOPY --from=build /app ./\nEXPOSE 3000\nCMD ["npm", "start"]\n',{}),
 'standalone':('Two stages and Next\'s standalone output',standalone(NODE+'-slim'),dict(setup=STAND)),
 'distroless':('The same on a distroless image',standalone('gcr.io/distroless/nodejs26-debian13','["server.js"]'),dict(setup=STAND)),
 'distroless-root-files':('Distroless as nonroot, the files still root\'s',standalone('gcr.io/distroless/nodejs26-debian13:nonroot','["server.js"]'),dict(setup=STAND)),
 'chainguard':('The same on Chainguard\'s image',standalone('cgr.dev/chainguard/node:latest','["server.js"]',own='--chown=65532:65532 '),dict(setup=STAND)),
 'zstd':('Layers compressed with zstd',N,dict(zstd=1)),
 'together':('All that helped, together',standalone('gcr.io/distroless/nodejs26-debian13:nonroot','["server.js"]',build=NODE+'-slim',own='--chown=nonroot ',inst='COPY package*.json ./\nRUN --mount=type=cache,target=/root/.npm npm ci\nCOPY . .\n',b2='RUN --mount=type=cache,target=/app/.next/cache npm run build\n'),dict(setup=STAND,ignore=IGN['next']))},
 'fastapi':{
 'requirements-first':('Copy the requirements first, then the code',r(P,('COPY . .\nRUN pip install -r requirements.txt\n','COPY requirements.txt .\nRUN pip install -r requirements.txt\nCOPY . .\n')),{}),
 'slim':('The slim base image',r(P,(PY,PY+'-slim')),{}),
 'alpine':('The Alpine base image',r(P,(PY,PY+'-alpine')),{}),
 'no-cache-dir':('pip install --no-cache-dir',r(P,('pip install','pip install --no-cache-dir')),{}),
 'cache-pip':('A cache mount for pip',B+r(P,('RUN pip install','RUN --mount=type=cache,target=/root/.cache/pip pip install')),{}),
 'uv':('uv in place of pip',B+r(P,('RUN pip install -r requirements.txt',f'COPY --from={UV} /uv /bin/\nRUN uv pip install --system --no-cache -r requirements.txt')),{}),
 'cache-uv':('uv with a cache mount',B+r(P,('RUN pip install -r requirements.txt',f'COPY --from={UV} /uv /bin/\nENV UV_LINK_MODE=copy\nRUN --mount=type=cache,target=/root/.cache/uv uv pip install --system -r requirements.txt')),{}),
 'no-pyc':('PYTHONDONTWRITEBYTECODE=1 (and pip --no-compile)',r(P,('RUN pip install','ENV PYTHONDONTWRITEBYTECODE=1\nRUN pip install --no-compile')),{}),
 'two-stages':('Two stages: a virtual environment, copied into slim',f'FROM {PY} AS build\nWORKDIR /app\nCOPY . .\nRUN python -m venv /venv && /venv/bin/pip install -r requirements.txt\n\nFROM {PY}-slim\nWORKDIR /app\nCOPY --from=build /venv /venv\nCOPY . .\nENV PATH=/venv/bin:$PATH\nEXPOSE 8000\nCMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]\n',{}),
 'apt-no-recommends':('apt-get install --no-install-recommends, lists removed',f'FROM {PY}-slim\nRUN apt-get update && apt-get install -y --no-install-recommends ffmpeg git && rm -rf /var/lib/apt/lists/*\n'+P.split('\n',1)[1],dict(before=f'FROM {PY}-slim\nRUN apt-get update && apt-get install -y ffmpeg git\n'+P.split('\n',1)[1])),
 'apt-clean-later':('apt lists removed in a later RUN',f'FROM {PY}-slim\nRUN apt-get update && apt-get install -y ffmpeg git\nRUN rm -rf /var/lib/apt/lists/*\n'+P.split('\n',1)[1],dict(before=f'FROM {PY}-slim\nRUN apt-get update && apt-get install -y ffmpeg git\n'+P.split('\n',1)[1])),
 'together':('All that helped, together',f'{B}FROM {PY}-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN --mount=from={UV},source=/uv,target=/bin/uv \\\n    --mount=type=cache,target=/root/.cache/uv \\\n    UV_LINK_MODE=copy uv pip install --system -r requirements.txt\nCOPY . .\nUSER nobody\nEXPOSE 8000\nCMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]\n',dict(ignore=IGN['fastapi'])),
 'together-alpine':('The same on Alpine',f'{B}FROM {PY}-alpine\nWORKDIR /app\nCOPY requirements.txt .\nRUN --mount=from={UV},source=/uv,target=/bin/uv \\\n    --mount=type=cache,target=/root/.cache/uv \\\n    UV_LINK_MODE=copy uv pip install --system -r requirements.txt\nCOPY . .\nUSER nobody\nEXPOSE 8000\nCMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]\n',dict(ignore=IGN['fastapi']))},
 'go':{
 'gomod-first':('Copy go.mod and go.sum first, go mod download',r(G,('COPY . .\n','COPY go.mod go.sum ./\nRUN go mod download\nCOPY . .\n')),{}),
 'dockerignore':('.dockerignore for .git',G,dict(ignore=IGN['go'])),
 'alpine':('The Alpine base image',r(G,(GO,GO+'-alpine')),{}),
 'cache-go':('Cache mounts for modules and the build cache',B+r(G,('RUN go build','RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build go build')),{}),
 'strip':('-ldflags="-s -w", on distroless',r(DISTRO,('go build -o','go build -ldflags="-s -w" -o')),dict(before=DISTRO)),
 'slim-stage':('Two stages, on Debian slim',r(G,(f'FROM {GO}',f'FROM {GO} AS build'),('EXPOSE','\nFROM debian:13-slim\nCOPY --from=build /server /server\nEXPOSE')),{}),
 'distroless':('Two stages, on distroless',DISTRO,{}),
 'scratch':('Two stages, on scratch',r(G,(f'FROM {GO}',f'FROM {GO} AS build'),('RUN go build','RUN CGO_ENABLED=0 go build'),('EXPOSE','\nFROM scratch\nCOPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/\nCOPY --from=build /server /server\nEXPOSE')),{}),
 'upx':('The program packed with UPX',r(G,('RUN go build -o /server ./examples/base','RUN apt-get update && apt-get install -y upx-ucl && CGO_ENABLED=0 go build -ldflags="-s -w" -o /server ./examples/base && upx -q /server'),(f'FROM {GO}',f'FROM {GO} AS build'),('EXPOSE','\nFROM gcr.io/distroless/static-debian13\nCOPY --from=build /server /server\nEXPOSE')),{}),
 'together':('All that helped, together',f'{B}FROM {GO} AS build\nWORKDIR /src\nCOPY go.mod go.sum ./\nRUN --mount=type=cache,target=/go/pkg/mod go mod download\nCOPY . .\nRUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build CGO_ENABLED=0 go build -ldflags="-s -w" -o /server ./examples/base\n\nFROM gcr.io/distroless/static-debian13:nonroot\nWORKDIR /home/nonroot\nCOPY --from=build /server ./\nEXPOSE 8090\nCMD ["./server", "serve", "--http=0.0.0.0:8090"]\n',dict(ignore=IGN['go']))}}
if 'list' in o:
    for k,v in T.items():
        for t,x in v.items(): print(f'{k}\t{t}\t{x[0]}')
    sys.exit()
if 'files' in o:                              # --files=DIR: every Dockerfile, to read and to link to
    for k,v in T.items():
        for t,x in [('plain',('',APPS[k]['plain'],{}))]+list(v.items()): os.makedirs(o['files'],exist_ok=True); open(f"{o['files']}/{k}-{t}.Dockerfile",'w').write(x[1])
    sys.exit()
if 'matrix' in o: print(json.dumps([dict(app=k,tip=t) for k,v in T.items() for t in v])); sys.exit()
app,tip=a[0],a[1]; A=APPS[app]; what,after,more=T[app][tip]; AT=os.path.abspath(o.get('at',os.environ.get('RUNNER_TEMP','/tmp')+'/tips')); dry='dry' in o; R=1 if dry else int(o.get('rounds',3))
def say(sort,/,**x): print(sort,json.dumps(dict(app=app,tip=tip,**x)),flush=True)
def run(c,cwd=None,limit=1500):
    s=time.monotonic(); p=subprocess.run(['bash','-c',c],cwd=cwd,capture_output=True,text=True,timeout=limit); return round((time.monotonic()-s)*1000),p.returncode,p.stdout+p.stderr
def bases(f): return [x for x in re.findall(r'^FROM (\S+)|--from=(\S+/\S+)|from=([^,\s]+/[^,\s]+)',f,re.M) for x in x if x and x not in ('scratch','build')]
os.makedirs(AT,exist_ok=True); src=f'{AT}/{app}'
if not os.path.isdir(src): A['make'](src)
sh('docker rm -f reg >/dev/null 2>&1 || true; docker run -d --name reg -p 127.0.0.1:5000:5000 registry:3 >/dev/null')
way={}
for w,f in (('before',more.get('before',A['plain'])),('after',after)):
    d=f'{AT}/{w}'; shutil.rmtree(d,ignore_errors=True); shutil.copytree(src,d,symlinks=True)
    if more.get('dev'): sh('npm install --no-audit --no-fund && npm run build && git init -q && git add -A && git -c user.name=a -c user.email=a@a commit -qm a',d)
    if w=='after':
        if more.get('setup'): sh(more['setup'],d)
        if more.get('ignore'): open(d+'/.dockerignore','w').write(more['ignore'])
    if MIRROR: f=re.sub(r'^FROM (node|python|golang|debian):',lambda m:f'FROM {MIRROR}{m[1]}:',f,flags=re.M)
    open(d+'/Dockerfile','w').write(f); way[w]=(d,f)
def build(w): return run(f'docker build -q -t t-{w} .',way[w][0])
for n in range(1,R+1):
    # (A dry pass builds each Dockerfile once; the plain one is the same for every tip, so with its first one alone.)
    for w in (('before','after') if n%2 else ('after','before')):
        if dry and w=='before' and not more.get('before') and not more.get('dev') and tip!=next(iter(T[app])): continue
        d,f=way[w]
        run('docker rm -f app >/dev/null 2>&1; docker image rm -f t-before t-after '+' '.join(set(bases(way['before'][1])+bases(way['after'][1])))+'; docker builder prune -af; docker image prune -f')
        ms,x,t=build(w); say('S',way=w,round=n,kind='first',exit=x,**({} if dry else {'ms':ms}))
        if x: print('\n'.join('#   '+l[:240] for l in t.strip().split('\n')[-14:]),flush=True); continue
        if n==1:
            q=sh(f"docker history --human=false --format '{{{{.Size}}}}' t-{w}").split(); disk=sum(int(float(k)) for k in q)
            sh(f'docker tag t-{w} localhost:5000/{w}'+(f" && docker buildx build -q --output type=image,name=localhost:5000/{w},push=true,compression=zstd,force-compression=true ." if more.get('zstd') and w=='after' else f' && docker push -q localhost:5000/{w}'),d)
            m=json.loads(sh(f'curl -q -s -H "Accept: application/vnd.oci.image.index.v1+json" -H "Accept: application/vnd.oci.image.manifest.v1+json" -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/{w}/manifests/latest'))
            if 'manifests' in m:
                k=next(z for z in m['manifests'] if z['platform']['os']=='linux'); m=json.loads(sh(f"curl -q -s -H 'Accept: application/vnd.oci.image.manifest.v1+json' -H 'Accept: application/vnd.docker.distribution.manifest.v2+json' localhost:5000/v2/{w}/manifests/{k['digest']}"))
            down=sum(l['size'] for l in m['layers'])
            v=run(f'docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v {AT}/trivy:/root/.cache aquasec/trivy:0.77.0 image -q --scanners vuln --format json t-{w} 2>/dev/null',limit=600)
            try: j=json.loads(v[2][v[2].index('{'):]); H={(z['VulnerabilityID']):z['Severity'] for y in j.get('Results') or [] for z in y.get('Vulnerabilities') or []}; known=[len(H),sum(s in ('HIGH','CRITICAL') for s in H.values())]
            except ValueError: known=None; print('#   Trivy gave no list:',v[1],v[2][-300:],flush=True)
            s=time.monotonic(); run(f'docker run -d --name app -p 127.0.0.1:18080:{A["port"]} t-{w}'); ans=None
            while time.monotonic()-s<30:
                if run(f'curl -q -s -f -m 2 -o /dev/null http://127.0.0.1:18080{A["at"]}')[1]==0: ans=round((time.monotonic()-s)*1000); break
                time.sleep(.05)
            rate=None
            if ans is not None:
                run(f'ab -q -n 300 -c 8 http://127.0.0.1:18080{A["at"]}'); q=re.search(r'Requests per second:\s+([\d.]+)',run(f'ab -q -t 8 -n 100000 -c 8 http://127.0.0.1:18080{A["at"]}')[2]); rate=round(float(q[1])) if q else None
            keeps=None
            if ans is not None and A.get('keeps'):
                for _ in range(2): h=run(f"curl -q -s -m 20 -o /dev/null -D - 'http://127.0.0.1:18080{A['keeps']}'")[2]; time.sleep(1)
                keeps=(re.search(r'x-nextjs-cache: (\w+)',h,re.I) or [0,h.split('\n')[0].strip()])[1]
            mem=sh("docker stats --no-stream --format '{{.MemUsage}}' app",quiet=False).split(' ')[0].strip(); who=run('docker exec app id -u')[2].strip()[:20]
            if ans is None: print('\n'.join('#   '+l[:240] for l in run('docker logs app')[2].strip().split('\n')[-8:]),flush=True)
            say('I',way=w,disk=round(disk/1e6,1),download=round(down/1e6,1),known=known,answers=None if ans is None else (0 if dry else ans),rps=(rate is not None) if dry else rate,memory=mem,**({'keeps':keeps} if keeps else {}),layers=len(m['layers']),user=who if who.isdigit() else ''); run('docker rm -f app')
        with open(f"{d}/{A['change']}",'a') as g: g.write(A['line'])
        ms,x,t=build(w); say('S',way=w,round=n,kind='rebuild',exit=x,**({} if dry else {'ms':ms}))
cpu=next((l.split(':',1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),'') if os.path.exists('/proc/cpuinfo') else ''
say('M',cpus=os.cpu_count(),processor=cpu,docker=sh("docker version --format '{{.Server.Version}}'").strip(),what=what)
