#!/usr/bin/env python3
"""swap.py PROJECT [--rounds=5] [--checks=types,lint,format,test,checkout] [--at=DIR] [--only=WORD] [--dry] [--plant]
swap.py PROJECT --install=fill|clear|own|downloads|modules|bun [--round=N]     the installs, step by step (round/action.yml), because
                what is kept between runs goes through GitHub's own cache, and that takes time too.

Times one change at a time at one real project, all on one machine, the ways in turns:
the project's own command, then the same check with one thing changed. Prints a line a run.
Before every run the machine is as new: nothing that a tool kept for itself is left (see fresh).
Nothing else is changed: a swap is made with the new tool's own migrate command. What that leaves
out, and what had to be changed by hand, is printed as F lines. --dry: one round, no times shown.
--only=bun: only the ways with that word in their name.
--plant: afterwards mistakes are planted (plants.py) and each tool says which it finds: green alone doesn't
say that a new tool checks the same. --rounds=0: nothing but that.
A check that takes the project over a minute is taken three times, not five. All own checks at once, as steps under
`parallel:` run, are timed against the same checks one after another.
(Each line is a letter and JSON: S a run, F what a swap left out, P what a tool found of the planted, M the machine.)"""
import json,os,re,shlex,shutil,signal,subprocess,sys,time,threading
HERE=os.path.dirname(os.path.abspath(__file__))
a=[x for x in sys.argv[1:] if not x.startswith('--')]; o=dict((x[2:]+'=1').split('=')[:2] for x in sys.argv[1:] if x.startswith('--'))
conf=json.load(open(HERE+'/projects.json')); name=a[0]; P=conf['projects'][name]; V=conf['tools']
AT=os.path.abspath(o.get('at',os.environ.get('RUNNER_TEMP','/tmp')+'/swap')); W=f'{AT}/{name}'; T=AT+'/tools'; K=f'{AT}/kept-{name}'; B=T+'/node_modules/.bin/'
R=int(o.get('rounds',1 if 'dry' in o or os.environ.get('DRY') else 5)); WANT=o.get('checks','types,lint,format,test,checkout').split(','); DRY='dry' in o or bool(os.environ.get('DRY')); LIMIT=float(o.get('limit',270)); T0=time.time()      # (minutes after which no new round begins: the job itself is stopped after 350)
TMP='/tmp/swap' if sys.platform=='linux' else K+'/tmp'      # (short: a test at React Router puts a socket there, whose whole path may have 108 letters)
for d in (AT,K,TMP,K+'/xdg'): os.makedirs(d,exist_ok=True)
ENV={**os.environ,'CI':'true','FORCE_COLOR':'0','NO_COLOR':'1','COREPACK_ENABLE_DOWNLOAD_PROMPT':'0','COREPACK_ENABLE_STRICT':'0','YARN_ENABLE_SCRIPTS':'0','npm_config_ignore_scripts':'true','npm_config_audit':'false','npm_config_fund':'false','HUSKY':'0',
     'TMPDIR':TMP,'XDG_CACHE_HOME':K+'/xdg','BUN_RUNTIME_TRANSPILER_CACHE_PATH':K+'/xdg/bun','COREPACK_HOME':AT+'/corepack'}      # (where tools keep things for the next time: emptied before each run)
for k in ('TERM','COLORTERM'): ENV.pop(k,None)
ENV['PATH']=AT+'/bin:'+ENV['PATH']
def say(kind,**x): print(kind,json.dumps({'project':name,**x},ensure_ascii=False),flush=True)
def run(cmd,cwd=None,limit=1500,env=None):
    """One command in a shell of its own: wall and CPU milliseconds, the most memory any of its programs had, exit code, output."""
    out=open(f'{K}/last.log','w+'); s=time.monotonic()
    p=subprocess.Popen(['bash','-c',cmd],cwd=cwd or W,env={**ENV,**(env or {})},stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
    t=threading.Timer(limit,lambda: os.killpg(p.pid,signal.SIGKILL)); t.start()
    _,st,u=os.wait4(p.pid,0); ms=(time.monotonic()-s)*1000; t.cancel(); p.returncode=0
    out.seek(0); text=out.read(); out.close()
    rss=u.ru_maxrss/(1<<20 if sys.platform=='darwin' else 1<<10)
    return round(ms),round((u.ru_utime+u.ru_stime)*1000),round(rss),os.waitstatus_to_exitcode(st),re.sub(r'\x1b\[[0-9;]*m','',text)
def must(cmd,cwd=None,what=''):
    ms,_,_,c,t=run(cmd,cwd)
    if c: say('F',check='prepare',way=what or cmd[:80],says=f'failed with {c}'); print(t[-3000:],flush=True); sys.exit(1)
    return t
def reports(check,t):
    """How many problems a run names (it says so in words that differ by tool)."""
    if check=='types':
        m=re.search(r'Found (\d+) error',t); return int(m.group(1)) if m else len(re.findall(r'error TS\d+',t))
    if check=='lint':
        for p in (r'✖ \d+ problems? \((\d+) errors?, (\d+) warn',r'\d+ problems? \((\d+) errors?, (\d+) warn'):
            m=re.search(p,t)
            if m: return f'{m[1]}e {m[2]}w'
        m=re.search(r'Found (\d+) warnings? and (\d+) errors?',t)
        if m: return f'{m[2]}e {m[1]}w'
        e,w=(re.search(r'Found (\d+) '+k,t) for k in ('error','warning'))
        return f'{e[1] if e else 0}e {w[1] if w else 0}w'
    if check=='format':
        for p in (r'issues found in (?:the )?(?:above )?(\d+) files?',r'in (\d+) files?\. Run Prettier',r'(\d+) files? need'):
            m=re.search(p,t)
            if m: return int(m[1])
        m=re.search(r'Found (\d+) error',t)
        return int(m[1]) if m else len(re.findall(r'^\[warn\] (?!Code|All)',t,re.M))
    if check=='test':
        l=next((l for l in t.split('\n') if re.match(r'\s*Tests?:?\s.*\d+ (passed|failed)',l) and 'Test Files' not in l),'')
        n=lambda w,x: (re.search(r'(\d+) '+w,x) or [0,0])[1]
        if l: return f"{n('passed',l)} passed {n('failed',l)} failed"
        return f"{n('pass',t)} passed {n('fail',t)} failed" if re.search(r'\d+ pass',t) else ''
    return ''
CLEAN='git checkout -q . && git clean -fdq -e node_modules'
STATE=re.compile(r'(^|/)node_modules/(\.pnpm-workspace-state[^/]*\.json|\.modules\.yaml|\.yarn-state\.yml|\.yarn-integrity|\.package-lock\.json|\.pnpm/lock\.yaml)$')      # (what a package manager writes down about its own install: without it the next pnpm throws all packages away. React Router's tests call pnpm)
def fresh():
    """As on a machine nobody has used: the project's files as git has them, and nothing that a tool kept for itself since the install,
    be it in node_modules, among ignored files, in the temporary folder or in ~/.cache. Says what was there."""
    must(CLEAN); was=[]
    for n,d in (('tmp',TMP),('~/.cache',K+'/xdg')): was+=[f'{n}/{x}' for x in os.listdir(d)]; shutil.rmtree(d,ignore_errors=True); os.makedirs(d,exist_ok=True)
    if not os.path.exists(K+'/ready'): return was
    new=[f[2:] for f in run(f'find . -path ./.git -prune -o -type f -newer {K}/ready -print')[4].split('\n') if f]
    rest=[f for f in new if 'node_modules/' not in f]; ignored=subprocess.run(['git','check-ignore','--stdin','-z'],input='\0'.join(rest).encode(),capture_output=True,cwd=W).stdout.decode().split('\0') if rest else []      # (a tracked file that a way only touched stays)
    for f in [f for f in new if 'node_modules/' in f and not STATE.search(f)]+[f for f in ignored if f]:
        try: os.remove(f'{W}/{f}'); was.append(f)
        except OSError: pass
    return was
def pm():
    if os.path.exists(W+'/pnpm-lock.yaml'): return 'pnpm'
    if os.path.exists(W+'/yarn.lock'): return 'yarn' if '__metadata' in open(W+'/yarn.lock').read(4000) else 'yarn1'
    return 'npm' if os.path.exists(W+'/package-lock.json') else 'none'
INSTALL={'pnpm':'corepack pnpm install --frozen-lockfile --ignore-scripts','yarn':'corepack yarn install --immutable --mode=skip-build','yarn1':'corepack yarn@1.22.22 install --frozen-lockfile --ignore-scripts','npm':'npm ci --ignore-scripts','none':'npm install --ignore-scripts'}
def prepare():
    must(f'mkdir -p {AT}/bin; [ -e {AT}/bin/yarn ] || corepack enable --install-directory {AT}/bin pnpm yarn',AT,'corepack')
    url='https://github.com/'+P['repo']
    if not os.path.isdir(W+'/.git'): must(f'git init -q {W} && cd {W} && git remote add origin {url} && git fetch -q --depth 60 origin {P["commit"]} && git checkout -q FETCH_HEAD',AT,'fetch')
    if not os.path.exists(T+'/ready'):
        os.makedirs(T,exist_ok=True); must('npm init -y >/dev/null && npm i --loglevel=error '+' '.join(f'{k}@{v}' for k,v in V.items())+' && (cd node_modules/bun && node install.js) && node_modules/.bin/bun --version',T,'tools'); open(T+'/ready','w').close()
    if not os.path.exists(K+'/installed'): must(INSTALL[pm()],what='install'); open(K+'/installed','w').close()
    if o.get('install'): return
    for c in P.get('prepare',[]): must(c)
    # (Beside the project's own packages, as one installs it: its plugins are looked for from there.)
    must(f'mkdir -p node_modules/@oxlint node_modules/@oxlint-tsgolint; for p in oxlint oxlint-tsgolint @oxlint/ @oxlint-tsgolint/; do for d in {T}/node_modules/$p*; do t=node_modules/${{d#{T}/node_modules/}}; [ -e "$t" ] || cp -R "$d" "$t"; done; done; rm -rf node_modules/@oxlint/migrate')
    fresh(); open(K+'/ready','w').close(); time.sleep(.05)      # (all that is newer than this was left by a run)
def ways():
    ts=P.get('tsconfig','tsconfig.json'); lint=P.get('lint'); fmt=P.get('format'); cfg=P.get('eslintrc') or next((f for f in ('eslint.config.js','eslint.config.mjs','eslint.config.ts') if os.path.exists(f'{W}/{f}')),'')
    lp=P.get('lint_paths','.'); fp=P.get('format_paths','.'); pre=P.get('lint_env',''); C=K+'/cache'
    five="git ls-files '*.ts' '*.tsx' '*.js' | grep -v '\\.d\\.ts$' | awk 'NR%37==1' | head -5 | while read -r f; do printf '// changed\\n' >> \"$f\"; done"
    w={}
    if P.get('types'):
        w['types']={'own':(P.get('types_before',''),P['types']),
            'own, yesterday\'s cache':(f'cp {K}/tsbuildinfo {C}-t; {five}; git ls-files -z | xargs -0 touch',f"{P['types']} --incremental --tsBuildInfoFile {C}-t"),
            'typescript 7':(P.get('ts7_fix',''),f'{B}tsc -p {ts} --noEmit'),'bun check':(P.get('ts7_fix',''),f'{B}bun check --no-script -p {ts} --no-pretty'),'tsrs':(P.get('ts7_fix',''),f'{B}tsrs -p {ts} --noEmit --fast')}
    if lint:
        w['lint']={'own':('',f'{pre} {lint}'),
            'own, all CPUs':('',f'{pre} {lint} --concurrency=auto') if P.get('eslint',0)>=9 else None,
            'own, yesterday\'s cache':(f'rm -rf {C}-l; cp -R {K}/eslint-cache {C}-l; {five}; git ls-files -z | xargs -0 touch',f'{pre} {lint} --cache --cache-location {C}-l/ --cache-strategy content'),
            'own, yesterday\'s cache as it comes':(f'rm -rf {C}-l; cp -R {K}/eslint-cache-plain {C}-l; {five}; git ls-files -z | xargs -0 touch',f'{pre} {lint} --cache --cache-location {C}-l/'),
            'oxlint':(f'{B}migrate {cfg} && node {HERE}/oxfix.mjs',f'node node_modules/oxlint/bin/oxlint {lp}') if cfg else None,
            'oxlint, with types':(f'{B}migrate --type-aware {cfg} && node {HERE}/oxfix.mjs',f'node node_modules/oxlint/bin/oxlint --type-aware {lp}') if cfg and P.get('typed_rules') else None,
            'bun lint':('',f'{pre} '+re.sub(r'(node( --\S+)* )?node_modules/(\.bin/eslint|eslint/bin/eslint\.js)',B+'bun lint --no-script',lint)),      # (the project's own command and flags, as Bun's documentation says)
            'biome':(f'{B}biome init >/dev/null; {B}biome migrate eslint --write',f'{B}biome lint --max-diagnostics=1 {lp}')}
    if fmt:
        w['format']={'own':('',fmt),
            'own, yesterday\'s cache':(f'rm -rf {C}-f; mkdir -p {C}-f; cp {K}/prettier-cache {C}-f/c; {five}; git ls-files -z | xargs -0 touch',f'{fmt} --cache --cache-location {C}-f/c'),
            'oxfmt':(f'{B}oxfmt --migrate=prettier',f'{B}oxfmt --check {("--ignore-path="+P["ignore"]+" ") if P.get("ignore") else ""}{fp}'),'bun fmt':(f'cp {P["ignore"]} .prettierignore' if P.get('ignore') else '',f'{B}bun fmt --check --no-script {fp}'),
            'biome':(f'{B}biome init >/dev/null; {B}biome migrate prettier --write',f'{B}biome format --max-diagnostics=1 {fp}')}
    if P.get('test'):
        t=P['test']; k=P['runner']; w['test']={'own':(P.get('test_before',''),t)}
        if k=='vitest': w['test'].update({'no isolation':(P.get('test_before',''),t+' --no-isolate'),'threads':(P.get('test_before',''),t+' --pool=threads')})
        if k=='jest': w['test'].update({'all CPUs':(P.get('test_before',''),t+' --maxWorkers=100%'),'own, yesterday\'s cache':(f'rm -rf {C}-j; cp -R {K}/jest-cache {C}-j; {five}; git ls-files -z | xargs -0 touch',f'{t} --cacheDirectory={C}-j')})
        w['test']['bun test']=(P.get('test_before',''),f'{B}bun test {P.get("bun_test","")}')
        w['test']['what a pull request reaches']=(P.get('test_before',''),'@reach')
    if 'checkout' in WANT:
        u='https://github.com/'+P['repo']; c=P['commit']; g=f'rm -rf {K}/c; git init -q {K}/c'
        w['checkout']={'one commit':(g,f'cd {K}/c && git fetch -q --no-tags --depth=1 {u} {c} && git checkout -q FETCH_HEAD'),'all history':(g,f"cd {K}/c && git remote add origin {u} && git fetch -q --prune origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*' && git checkout -q {c}"),
            'all history, files later':(g,f"cd {K}/c && git remote add origin {u} && git fetch -q --prune --filter=blob:none origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*' && git checkout -q {c}")}
    w={c:{k:v for k,v in x.items() if v and o.get('only','') in k} for c,x in w.items() if c in WANT}
    return {c:x for c,x in w.items() if x}
def reach():
    """The last five changes to the project's code (three where the tests take over a minute): the tests each can reach; the middle one's time."""
    log=must("git log --format=%h -50").split(); out=[]
    for h in log:
        f=[x for x in must(f'git show --name-only --format= {h}').split('\n') if re.search(r'\.(ts|tsx|js|jsx|mjs|vue)$',x) and os.path.exists(f'{W}/{x}')]
        if not f: continue
        fs=' '.join(f"'{x}'" for x in f[:40]); t=P['test']
        cmd=re.sub(r'\bvitest run\b','vitest related --run',t)+f' {fs} --passWithNoTests' if P['runner']=='vitest' else f'{t} --findRelatedTests {fs} --passWithNoTests'
        fresh(); out.append(run(cmd))
        if len(out)==(3 if TOOK.get('test',0)>60 else 5): break
    return sorted(out)[len(out)//2] if out else None
def fill():
    """What a run of yesterday left: the caches of TypeScript, ESLint, Prettier and Jest, of the project as it is."""
    if 'types' in WANT and P.get('types'): run(f"{P['types']} --incremental --tsBuildInfoFile {K}/tsbuildinfo"); must(CLEAN)
    if 'test' in WANT and P.get('test') and P['runner']=='jest': run(f"{P['test']} --cacheDirectory={K}/jest-cache"); must(CLEAN)
    if 'lint' in WANT and P.get('lint'):
        for d,x in (('eslint-cache',' --cache-strategy content'),('eslint-cache-plain','')): os.makedirs(f'{K}/{d}',exist_ok=True); run(f"{P.get('lint_env','')} {P['lint']} --cache --cache-location {K}/{d}/{x}")
    if 'format' in WANT and P.get('format'): run(f"{P['format']} --cache --cache-location {K}/prettier-cache"); must(CLEAN)
def installs(step):
    """The project's own install with nothing kept, with the downloads kept, with node_modules kept instead, and Bun's: each from an empty start.
    What GitHub's cache takes to bring the kept things back is in the time: the clock starts at `clear`."""
    m=pm(); own=INSTALL[m]; S0=K+'/store'; env={'pnpm':f'pnpm_config_store_dir={S0} npm_config_store_dir={S0}','npm':f'npm_config_cache={S0}','yarn1':f'YARN_CACHE_FOLDER={S0}','yarn':f'YARN_CACHE_FOLDER={S0} YARN_ENABLE_GLOBAL_CACHE=false','none':f'npm_config_cache={S0}'}[m]
    tops=lambda: sorted(x[2:] for x in must('find . -name node_modules -prune').split('\n') if x); files=lambda: int(must('find . -path "*/node_modules/*" -type f | wc -l').strip())
    def clear(): must('find . -name node_modules -prune -exec rm -rf {} +'); [shutil.rmtree(d,ignore_errors=True) for d in (K+'/store',K+'/bun',TMP,K+'/xdg')]; [os.makedirs(d,exist_ok=True) for d in (TMP,K+'/xdg')]; must(CLEAN)
    if step=='clear': clear(); open(K+'/start','w').write(repr(time.time())); return
    if step=='fill':
        clear(); must(f'{env} {own}',what='install'); n=files(); open(K+'/files','w').write(str(n)); mb=lambda x: int(must(f'du -sm {x}').split()[0])      # (stops here if the package manager kept its downloads elsewhere: then "nothing kept" would be untrue)
        say('F',check='install',way='node_modules kept',says=f'{n:,} files in {len(tops())} folders, {sum(mb(x) for x in tops())} MB; the downloads {mb(S0)} MB')
        if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'],'a').write(f'store={S0}\nmodules<<END\n'+'\n'.join(f'{W}/{x}' for x in tops())+'\nEND\n')
        return
    way={'own':'own, nothing kept','downloads':'own, its cache kept','modules':'node_modules kept','bun':'bun install, nothing kept'}[step]
    ms,_,_,x,out=run(f'BUN_INSTALL_CACHE_DIR={K}/bun {B}bun install --ignore-scripts' if step=='bun' else f'{env} {own}') if step!='modules' else (0,0,0,0,'')
    if step in ('downloads','modules'): ms=round((time.time()-float(open(K+'/start').read()))*1000)
    if step=='modules': n=files() if os.path.isdir(W+'/node_modules') else 0; x=int(n!=int(open(K+'/files').read())) or run('node_modules/.bin/prettier --version')[3]; out=f'{n} files came back'
    say('S',check='install',way=way,round=int(o.get('round',1)),**({} if DRY else {'ms':ms}),exit=x,reports='')
    if x: print('\n'.join('#   '+l[:220] for l in out.strip().split('\n')[-8:]),flush=True)
TOOK={}; RED=set(); prepare()
if o.get('install'): installs(o['install']); sys.exit()
W0=ways(); R and fill()
def rounds(L):
    last=None; told=set()
    def new():      # (what a tool of the project keeps for itself is told once)
        was=fresh()
        if not os.path.isdir(W+'/node_modules/.bin'): sys.exit(f'STOP: node_modules is gone, after {last}')
        if was and last and last[1]=='own' and last not in told:
            told.add(last); tops=sorted({'/'.join(x.split('/')[:x.split('/').index('node_modules')+2 if 'node_modules' in x.split('/') else 2]) for x in was}); say('F',check=last[0],way='own',says=f'keeps for itself: {len(was)} files, in '+', '.join(tops[:6]))
    longest=0; began=time.time()
    for r in range(1,R+1):
        if r>1 and (time.time()-T0+longest)/60>LIMIT: say('F',check='all',way='own',says=f'stopped after {r-1} rounds: another would not end within {LIMIT} minutes'); break
        now={}; began=time.time()
        for c in [c for c in L if c in W0 and (r<=3 or TOOK.get(c,0)<60)]:
            ks=list(W0[c]); ks=ks[(r-1)%len(ks):]+ks[:(r-1)%len(ks)]
            for k in ks:
                if (c,k) in RED: continue                       # (tests that a swap breaks end early: once is enough to know, and their time says nothing)
                before,cmd=W0[c][k]
                if c!='checkout': new(); last=(c,k)
                if before:
                    _,_,_,x,t=run(before,W if c!='checkout' else K)
                    if x: say('S',check=c,way=k,round=r,exit=x,note='could not be set up'); print('\n'.join('#   '+l for l in t.strip().split('\n')[-6:])[:900],flush=True); continue
                    if r==1: [say('F',check=c,way=k,says=l.strip()[:200]) for l in t.split('\n') if re.search(r'created with|Skipped \d+ rules|left out|have been migrated|changed by hand',l)]
                # (A swap that takes four times as long as the project's own check is stopped: it has lost, or it hangs.)
                res=reach() if cmd=='@reach' else run(cmd,W if c!='checkout' else K,1500 if k==next(iter(W0[c])) or c not in TOOK else max(120,4*TOOK[c]))
                if not res: continue
                ms,cpu,rss,x,t=res; n=reports(c,t)
                if k==next(iter(W0[c])): TOOK[c]=max(TOOK.get(c,0),ms/1000)
                if k=='own': now[c]=(ms,x)
                if c=='test' and x: RED.add((c,k))
                say('S',check=c,way=k,round=r,**({} if DRY else {'ms':ms,'cpu_ms':cpu}),memory_mb=rss,exit=x,reports=n)
                if r==1 and x: print('\n'.join('#   '+l[:220] for l in t.strip().split('\n')[-8:]),flush=True)
        if len(now)>1 and r<=3:      # all of them at once, as `parallel:` starts them: each a process of its own
            new(); last=None; cs=list(now); cmd=' '.join(f'( {W0[c]["own"][1]} ) > {K}/at-{c}.log 2>&1 & p{i}=$!;' for i,c in enumerate(cs))+' x=0; '+' '.join(f'wait $p{i} || {{ x=1; echo "red: {c}"; tail -5 {K}/at-{c}.log; }};' for i,c in enumerate(cs))+' exit $x'
            ms,cpu,rss,x,t=run(cmd); hm=lambda v: {} if DRY else {'ms':v}
            say('S',check='steps',way='own',round=r,**hm(sum(v[0] for v in now.values())),exit=max(v[1] for v in now.values()),reports=len(cs)); say('S',check='steps',way='at once',round=r,**hm(ms),memory_mb=rss,exit=x,reports=len(cs))
            if x: print('\n'.join('#   '+l[:220] for l in t.strip().split('\n')[-8:]),flush=True)
        longest=max(longest,time.time()-began)
def found(kind,t,f):
    """Which lines a tool reports in the planted file: {line: does it turn CI red}."""
    out={}; put=lambda l,red: out.__setitem__(l,out.get(l,False) or red)
    if kind=='types':
        for m in re.finditer(r'^(.+?)\((\d+),\d+\): error TS\d+',t,re.M):
            if os.path.abspath(f'{W}/{m[1]}')==f: put(int(m[2]),True)
        return out
    i=min([x for x in (t.find('[{'),t.find('{ "diag'),t.find('{"summary"')) if x>=0],default=-1)
    if i<0: return None
    try: d,_=json.JSONDecoder().raw_decode(t[i:])
    except ValueError: return None
    if isinstance(d,list): [put(m['line'],m['severity']==2) for x in d for m in x['messages'] if 'line' in m]
    else:
        for m in d['diagnostics']:
            l=[x['span']['line'] for x in m.get('labels') or []][:1] or ([m['location']['start']['line']] if (m.get('location') or {}).get('start') else [])
            for x in l: put(x,m['severity']=='error')
    return out
def plant():
    """Plants mistakes and asks every tool that was green (or red for its own reasons) which of them it finds."""
    from plants import LINT,TYPES,FORMAT
    ls=must("git ls-files -z").split('\0'); code=lambda f,e: f.endswith(e) and not re.search(r'\.d\.|(^|/)(test|tests|__tests__|e2e|dist|scripts|config|examples?|docs|fixtures|storybook|benchmarks?|website)/|\.(test|spec|config|stories)\.',f)
    size=lambda f: len(open(f'{W}/{f}',errors='replace').read().split('\n')); mod=lambda f: re.search(r'^(export|import) ',open(f'{W}/{f}',errors='replace').read(),re.M)
    def add(f,lines):
        t=open(f'{W}/{f}').read().rstrip('\n')+'\n'; n=t.count('\n'); open(f'{W}/{f}','w').write(t+'\n'.join(lines)+'\n'); return n+1
    if 'types' in WANT and P.get('types'):
        inside={os.path.relpath(x,W) for x in run(f"node_modules/.bin/tsc -p {P.get('tsconfig','tsconfig.json')} --noEmit --listFilesOnly")[4].split('\n') if x.startswith('/')}
        fs=sorted([f for f in ls if f in inside and code(f,('.ts',)) and mod(f)],key=size); must(CLEAN)
        if fs:
            f=fs[len(fs)//2]; own=None
            for k,(before,cmd) in W0.get('types',{}).items():
                if 'cache' in k: continue
                must(CLEAN)
                if before: must(before)
                n=add(f,TYPES); got=found('types',run(cmd)[4],f'{W}/{f}'); got={l-n for l in got if l>=n}
                if own is None: own=got; say('P',check='types',way=k,file=f,planted=len(TYPES),own=sorted(own)); continue
                say('P',check='types',way=k,file=f,own=len(own),found=len(own&got),missed=[TYPES[i] for i in sorted(own-got)],more=len(got-own))
            must(CLEAN)
    if 'lint' in WANT and P.get('lint'):
        paths=P.get('lint_paths','.').split(); under=lambda f: '.' in paths or any(f.startswith(p+'/') for p in paths)
        def answer(k,before,cmd,f):
            words=[w for w in shlex.split(cmd.strip()) if w not in paths]; js={'biome':'--reporter=json','oxlint':'--format json','oxlint, with types':'--format json'}.get(k,'--format json'); words=[w for w in words if not w.startswith('--max-diagnostics')]+(['--max-diagnostics=none'] if k=='biome' else [])
            return ' '.join(shlex.quote(w) if '=' not in w or w.startswith('-') else w for w in words)+f' {js} {shlex.quote(f)}'
        for kinds,ext in (('j t u',('.ts',)),('j t x',('.tsx',)),('j',('.js','.mjs')),('j x',('.jsx',))):
            fs=sorted([f for f in ls if code(f,ext) and under(f) and mod(f)],key=size)
            for f in fs[len(fs)//2:len(fs)//2+4]:                     # (a file its own ESLint passes over says nothing: the next one)
                L=[l for x,l in LINT if x in kinds.split()]; own=None; strict='--max-warnings' in P['lint']
                for k,(before,cmd) in W0.get('lint',{}).items():
                    if 'cache' in k or 'CPUs' in k: continue
                    must(CLEAN)
                    if before and run(before)[3]: say('P',check='lint',way=k,file=f,note='could not be set up'); continue
                    n=add(f,L); res=run(answer(k,before,cmd,f)); got=found('lint',res[4],f'{W}/{f}')
                    if got is None and own is None and res[4].strip()=='[]': break      # (its own ESLint passes over this file)
                    if got is None: say('P',check='lint',way=k,file=f,exit=res[3],note='gave no answer',says=res[4].strip()[-300:])
                    if got is None and own is None: break
                    if got is None: continue
                    red={l-n for l,x in got.items() if l>=n and (x or strict)}; any_={l-n for l in got if l>=n}
                    if own is None:
                        if not red: break
                        own=red; say('P',check='lint',way=k,file=f,planted=len(L),own=len(own)); continue
                    say('P',check='lint',way=k,file=f,own=len(own),found=len(own&red),as_warning=len((own&any_)-red),missed=[L[i] for i in sorted(own-any_)],more=len(red-own))
                if own: break
        must(CLEAN)
    if 'format' in WANT and P.get('format'):
        def one(cmd,f,write=False):
            words=[w for w in shlex.split(cmd) if w!='.' and '*' not in w and not w.startswith('!') and not (write and w=='--check')]
            return ' '.join(shlex.quote(w) for w in words)+(' --write' if write and '/biome ' in cmd else '')+' '+shlex.quote(f)
        for ext,bad in FORMAT.items():
            fs=sorted([f for f in ls if f.endswith(ext) and (code(f,(ext,)) or ext not in ('.ts','.js'))],key=size); own=False
            for f in fs[len(fs)//2:len(fs)//2+4]:
                x=f'{W}/{f}'
                for k,(before,cmd) in W0.get('format',{}).items():
                    if 'cache' in k: continue
                    must(CLEAN)
                    if before and run(before)[3]: say('P',check='format',way=k,file=f,of=ext,note='could not be set up'); continue
                    if k!='own': run(one(cmd,f,True))                 # (a new formatter gets its own style first, then the mistake)
                    e=run(one(cmd,f)); t=open(x).read()
                    if e[3]:
                        if k=='own': break
                        say('P',check='format',way=k,file=f,of=ext,own=1,found=0,says=' '.join(e[4].split())[-160:]); continue
                    open(x,'w').write(re.sub(r'^(\s*)"',r'\1    "',t,count=1,flags=re.M) if bad is None else t.rstrip('\n')+'\n'+bad); e=run(one(cmd,f))
                    if k=='own' and not e[3]: break
                    own=True; say('P',check='format',way=k,file=f,of=ext,own=1,found=int(e[3]!=0),says='' if e[3] else ' '.join(e[4].split())[-160:])
                if own: break
        must(CLEAN)
rounds([c for c in WANT if c!='checkout'])
if 'plant' in o: plant()
rounds([c for c in WANT if c=='checkout']); must(CLEAN)      # (The installs come after all this, in steps of their own: each takes all packages away, the new linters we put beside them too.)
cpu=next((l.split(':',1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),'') if os.path.exists('/proc/cpuinfo') else 'a Mac'
say('M',cpus=os.cpu_count(),processor=cpu,node=must('node -v').strip())
