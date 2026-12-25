#!/usr/bin/env python3
"""swap.py PROJECT [--rounds=5] [--checks=checkout,install,types,lint,format,test] [--at=DIR] [--only=WORD] [--dry]

Times one change at a time at one real project, all on one machine, the ways in turns:
the project's own command, then the same check with one thing changed. Prints a line a run.
Nothing else is changed: a swap is made with the new tool's own migrate command. What that leaves
out, and what had to be changed by hand, is printed as F lines. --dry: one round, no times shown.
--only=bun: only the ways with that word in their name.
A check that takes the project over a minute is taken three times, not five.
(Each line is a letter and JSON: S a run, F what a swap left out, M the machine.)"""
import json,os,re,shutil,signal,subprocess,sys,time,threading
HERE=os.path.dirname(os.path.abspath(__file__))
a=[x for x in sys.argv[1:] if not x.startswith('--')]; o=dict((x[2:]+'=1').split('=')[:2] for x in sys.argv[1:] if x.startswith('--'))
conf=json.load(open(HERE+'/projects.json')); name=a[0]; P=conf['projects'][name]; V=conf['tools']
AT=os.path.abspath(o.get('at',os.environ.get('RUNNER_TEMP','/tmp')+'/swap')); W=f'{AT}/{name}'; T=AT+'/tools'; K=f'{AT}/kept-{name}'; B=T+'/node_modules/.bin/'
R=1 if 'dry' in o else int(o.get('rounds',5)); WANT=o.get('checks','checkout,install,types,lint,format,test').split(',')
os.makedirs(AT,exist_ok=True); os.makedirs(K,exist_ok=True)
ENV={**os.environ,'CI':'true','FORCE_COLOR':'0','NO_COLOR':'1','COREPACK_ENABLE_DOWNLOAD_PROMPT':'0','COREPACK_ENABLE_STRICT':'0','YARN_ENABLE_SCRIPTS':'0','npm_config_ignore_scripts':'true','npm_config_audit':'false','npm_config_fund':'false','HUSKY':'0'}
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
    for c in P.get('prepare',[]): must(c)
    # (Beside the project's own packages, as one installs it: its plugins are looked for from there.)
    must(f'mkdir -p node_modules/@oxlint node_modules/@oxlint-tsgolint; for p in oxlint oxlint-tsgolint @oxlint/ @oxlint-tsgolint/; do for d in {T}/node_modules/$p*; do t=node_modules/${{d#{T}/node_modules/}}; [ -e "$t" ] || cp -R "$d" "$t"; done; done; rm -rf node_modules/@oxlint/migrate')
def ways():
    ts=P.get('tsconfig','tsconfig.json'); lint=P.get('lint'); fmt=P.get('format'); cfg=P.get('eslintrc') or next((f for f in ('eslint.config.js','eslint.config.mjs','eslint.config.ts') if os.path.exists(f'{W}/{f}')),'')
    lp=P.get('lint_paths','.'); fp=P.get('format_paths','.'); pre=P.get('lint_env',''); C=K+'/cache'
    five="git ls-files '*.ts' '*.tsx' '*.js' | grep -v '\\.d\\.ts$' | awk 'NR%37==1' | head -5 | while read -r f; do printf '// changed\\n' >> \"$f\"; done"
    w={}
    if P.get('types'):
        w['types']={'own':(P.get('types_before',''),P['types']),
            'typescript 7':(P.get('ts7_fix',''),f'{B}tsc -p {ts} --noEmit'),'bun check':(P.get('ts7_fix',''),f'{B}bun check --no-script -p {ts} --no-pretty'),'tsrs':(P.get('ts7_fix',''),f'{B}tsrs -p {ts} --noEmit --fast')}
    if lint:
        w['lint']={'own':('',f'{pre} {lint}'),
            'own, all CPUs':('',f'{pre} {lint} --concurrency=auto') if P.get('eslint',0)>=9 else None,
            'own, yesterday\'s cache':(f'rm -rf {C}-l; cp -R {K}/eslint-cache {C}-l; {five}; git ls-files -z | xargs -0 touch',f'{pre} {lint} --cache --cache-location {C}-l/ --cache-strategy content'),
            'own, yesterday\'s cache as it comes':(f'rm -rf {C}-l; cp -R {K}/eslint-cache-plain {C}-l; {five}; git ls-files -z | xargs -0 touch',f'{pre} {lint} --cache --cache-location {C}-l/'),
            'oxlint':(f'{B}migrate {cfg} && node {HERE}/oxfix.mjs',f'node node_modules/oxlint/bin/oxlint {lp}') if cfg else None,
            'oxlint, with types':(f'{B}migrate --type-aware {cfg} && node {HERE}/oxfix.mjs',f'node node_modules/oxlint/bin/oxlint --type-aware {lp}') if cfg and P.get('typed_rules') else None,
            'bun lint':('',f'{B}bun lint --no-script {P.get("bun_lint","")} {lp}'),
            'biome':(f'{B}biome init >/dev/null; {B}biome migrate eslint --write',f'{B}biome lint --max-diagnostics=1 {lp}')}
    if fmt:
        w['format']={'own':('',fmt),
            'own, yesterday\'s cache':(f'rm -rf {C}-f; mkdir -p {C}-f; cp {K}/prettier-cache {C}-f/c; {five}; git ls-files -z | xargs -0 touch',f'{fmt} --cache --cache-location {C}-f/c'),
            'oxfmt':(f'{B}oxfmt --migrate=prettier',f'{B}oxfmt --check {("--ignore-path="+P["ignore"]+" ") if P.get("ignore") else ""}{fp}'),'bun fmt':(f'cp {P["ignore"]} .prettierignore' if P.get('ignore') else '',f'{B}bun fmt --check --no-script {fp}'),
            'biome':(f'{B}biome init >/dev/null; {B}biome migrate prettier --write',f'{B}biome format --max-diagnostics=1 {fp}')}
    if P.get('test'):
        t=P['test']; k=P['runner']; w['test']={'own':(P.get('test_before',''),t)}
        if k=='vitest': w['test'].update({'no isolation':(P.get('test_before',''),t+' --no-isolate'),'threads':(P.get('test_before',''),t+' --pool=threads')})
        if k=='jest': w['test'].update({'all CPUs':(P.get('test_before',''),t+' --maxWorkers=100%')})
        w['test']['bun test']=(P.get('test_before',''),f'{B}bun test {P.get("bun_test","")}')
        w['test']['what a pull request reaches']=(P.get('test_before',''),'@reach')
    if 'install' in WANT and pm()!='none':
        store={'pnpm':'corepack pnpm config set store-dir '+K+'/store --location=project','yarn1':'','npm':'','yarn':''}[pm()]
        own=INSTALL[pm()]; env={'pnpm':f'npm_config_store_dir={K}/store','npm':f'npm_config_cache={K}/store','yarn1':f'YARN_CACHE_FOLDER={K}/store','yarn':f'YARN_CACHE_FOLDER={K}/store YARN_ENABLE_GLOBAL_CACHE=false'}[pm()]
        gone='find . -name node_modules -prune -exec rm -rf {} +'
        w['install']={'own, nothing kept':(f'{gone}; rm -rf {K}/store',f'{env} {own}'),'own, its cache kept':(gone,f'{env} {own}'),
            'bun install, nothing kept':(f'{gone}; rm -rf {K}/bun',f'BUN_INSTALL_CACHE_DIR={K}/bun {B}bun install --ignore-scripts'),'bun install, its cache kept':(gone,f'BUN_INSTALL_CACHE_DIR={K}/bun {B}bun install --ignore-scripts')}
    if 'checkout' in WANT:
        u='https://github.com/'+P['repo']; c=P['commit']; g=f'rm -rf {K}/c; git init -q {K}/c'
        w['checkout']={'one commit':(g,f'cd {K}/c && git fetch -q --no-tags --depth=1 {u} {c} && git checkout -q FETCH_HEAD'),'all history':(g,f"cd {K}/c && git remote add origin {u} && git fetch -q --prune origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*' && git checkout -q {c}"),
            'all history, files later':(g,f"cd {K}/c && git remote add origin {u} && git fetch -q --prune --filter=blob:none origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*' && git checkout -q {c}")}
    w={c:{k:v for k,v in x.items() if v and o.get('only','') in k} for c,x in w.items() if c in WANT}
    return {c:x for c,x in w.items() if x}
def reach():
    """The last five changes to the project's code: the tests each can reach, one after another; the middle one's time."""
    log=must("git log --format=%h -50").split(); out=[]
    for h in log:
        f=[x for x in must(f'git show --name-only --format= {h}').split('\n') if re.search(r'\.(ts|tsx|js|jsx|mjs|vue)$',x) and os.path.exists(f'{W}/{x}')]
        if not f: continue
        fs=' '.join(f"'{x}'" for x in f[:40]); t=P['test']
        cmd=re.sub(r'\bvitest run\b','vitest related --run',t)+f' {fs} --passWithNoTests' if P['runner']=='vitest' else f'{t} --findRelatedTests {fs} --passWithNoTests'
        out.append(run(cmd)); 
        if len(out)==5: break
    return sorted(out)[len(out)//2] if out else None
def fill():
    """What a run of yesterday left: ESLint's and Prettier's own caches, of the project as it is."""
    if 'lint' in WANT and P.get('lint'):
        for d,x in (('eslint-cache',' --cache-strategy content'),('eslint-cache-plain','')): os.makedirs(f'{K}/{d}',exist_ok=True); run(f"{P.get('lint_env','')} {P['lint']} --cache --cache-location {K}/{d}/{x}")
    if 'format' in WANT and P.get('format'): run(f"{P['format']} --cache --cache-location {K}/prettier-cache"); must(CLEAN)
prepare(); W0=ways(); fill(); TOOK={}
order=[(c,k) for c in WANT if c in W0 for k in W0[c]]
for r in range(1,R+1):
    for c in [c for c in WANT if c in W0 and (r<=3 or TOOK.get(c,0)<60)]:
        ks=list(W0[c]); ks=ks if c=='install' else ks[(r-1)%len(ks):]+ks[:(r-1)%len(ks)]
        for k in ks:
            before,cmd=W0[c][k]
            if c!='checkout': must(CLEAN)
            if before:
                _,_,_,x,t=run(before,W if c!='checkout' else K)
                if x: say('S',check=c,way=k,round=r,exit=x,note='could not be set up'); print('\n'.join('#   '+l for l in t.strip().split('\n')[-6:])[:900],flush=True); continue
                if r==1: [say('F',check=c,way=k,says=l.strip()[:200]) for l in t.split('\n') if re.search(r'created with|Skipped \d+ rules|left out|have been migrated|changed by hand',l)]
            # (A swap that takes four times as long as the project's own check is stopped: it has lost, or it hangs.)
            res=reach() if cmd=='@reach' else run(cmd,W if c!='checkout' else K,1500 if k==next(iter(W0[c])) or c not in TOOK else max(120,4*TOOK[c]))
            if not res: continue
            ms,cpu,rss,x,t=res; n=reports(c,t)
            if k==next(iter(W0[c])): TOOK[c]=max(TOOK.get(c,0),ms/1000)
            say('S',check=c,way=k,round=r,**({} if 'dry' in o else {'ms':ms,'cpu_ms':cpu}),memory_mb=rss,exit=x,reports=n)
            if r==1 and x: print('\n'.join('#   '+l[:220] for l in t.strip().split('\n')[-8:]),flush=True)
if 'install' in WANT: must(CLEAN)
cpu=next((l.split(':',1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),'') if os.path.exists('/proc/cpuinfo') else 'a Mac'
say('M',cpus=os.cpu_count(),processor=cpu,node=must('node -v').strip())
