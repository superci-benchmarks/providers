#!/usr/bin/env python3
"""measure.py GROUP [--at=DIR] [--only=WORD]      measure.py --list | --groups

What a command prints, in tokens: as an agent types it, and said quietly. Then the thing the command looks at is broken on
purpose and the quiet one is run again: a quiet command that hides why it failed costs more than it saves, so that is told.
The output goes to a pipe, with the variables Claude Code sets and without those of a CI machine, as in an agent's shell.
Tokens by o200k_base (tiktoken), OpenAI's public tokenizer; other models' counts differ by some percent.
Prints a letter and JSON a line: S a row, M the machine."""
import json,os,re,subprocess,sys,time
a=[x for x in sys.argv[1:] if not x.startswith('--')]; o=dict((x[2:]+'=1').split('=')[:2] for x in sys.argv[1:] if x.startswith('--'))
AT=os.path.abspath(o.get('at',os.environ.get('RUNNER_TEMP','/tmp')+'/reads'))
def repo(name,ref,prepare=''): return dict(name=name,ref=ref,prepare=prepare)
VUE=repo('vuejs/core','20e2eef27b04b2a2195c8cadffd3f7b00631512d'); RHF=repo('react-hook-form/react-hook-form','39e152e350737a14fdbe436d57e648b692ac10f6')
PNPM='corepack pnpm install --frozen-lockfile --ignore-scripts'
#   group: (project, [(id, as it comes, said quietly, before each run, how it is broken, what must then be read)])
#   {f} is where the project lies
G={
'git':(VUE,[
 ('git log','git log','git log --oneline -20','','',''),
 ('git show','git show HEAD~3','git show --stat HEAD~3','','',''),
 ('git diff, a lockfile in it','git diff HEAD~40','git diff HEAD~40 --stat -- . ":!*lock*"','','',''),
 ('git blame','git blame packages/runtime-core/src/renderer.ts','git blame -L 100,140 packages/runtime-core/src/renderer.ts','','',''),
 ('git branch -a','git branch -a','git branch --show-current','','',''),
 ('git status, after a build','git status','git status -sb','mkdir -p out && for i in $(seq 40); do echo x > new-$i.txt; done','',''),
]),
'files':(dict(VUE,prepare=PNPM),[
 ('ls -R','ls -R','git ls-files packages/reactivity','','',''),
 ('find','find . -name "*.ts"','git ls-files "*.ts" | head -100','','',''),
 ('grep -rn','grep -rn "defineProps" .','git grep -n "defineProps" -- packages/runtime-core/src','','',''),
 ('cat a lockfile','cat pnpm-lock.yaml','corepack pnpm why vite --depth=0','','',''),
 ('ls -la node_modules','ls -la node_modules node_modules/.pnpm','ls node_modules','','',''),
 ('a docs page','curl -s https://code.claude.com/docs/en/hooks','curl -s https://code.claude.com/docs/en/hooks.md','','',''),
]),
'github':(VUE,[
 ('gh run view --log','gh run view $RUN -R $R --log','gh run view $RUN -R $R --log-failed | tail -60','','',''),
 ('gh api, pull requests','gh api repos/vuejs/core/pulls','gh api repos/vuejs/core/pulls --jq ".[]|[.number,.title]|@tsv"','','',''),
 ('gh pr diff','gh pr diff $PR -R vuejs/core','gh pr diff $PR -R vuejs/core --name-only','','',''),
 ('gh pr checks','gh api repos/vuejs/core/commits/main/check-runs','gh pr checks $PR -R vuejs/core','','',''),
 ('gh repo view','gh api repos/vuejs/core','gh repo view vuejs/core --json defaultBranchRef,description','','',''),
]),
'js':(dict(VUE,prepare=PNPM),[
 ('pnpm install','corepack pnpm install --frozen-lockfile --ignore-scripts','corepack pnpm install --frozen-lockfile --ignore-scripts --loglevel=error','rm -rf node_modules packages/*/node_modules packages-private/*/node_modules "$(corepack pnpm store path)"','sed -i "0,/\\"vite\\":/s//\\"vite-not-there\\":/" package.json','ERR_PNPM|not up to date|OUTDATED'),
 ('vitest','npx vitest run --project "unit*"','npx vitest run --project "unit*" --reporter=dot','','sed -i "0,/toBe(/s//toBe(4321 + /" packages/reactivity/__tests__/computed.spec.ts','4321'),
 ('vitest --coverage','npx vitest run --project "unit*" --coverage','npx vitest run --project "unit*" --reporter=dot --coverage --coverage.reporter=text-summary','','',''),
 ('prettier --write','npx prettier --write .','npx prettier --write . --log-level=warn','','echo "const = ;" >> packages/shared/src/index.ts','SyntaxError'),
 ('eslint, with warnings','npx eslint . --rule "no-console: warn"','npx eslint . --rule "no-console: warn" --quiet','','echo "const enum Zz { A }; debugger" >> packages/shared/src/index.ts','error'),
]),
'npm':(repo('recharts/recharts','4fcb59c8d366b975044a12ccdba2188d3cae1c00'),[
 ('npm ci','npm ci --ignore-scripts','npm ci --ignore-scripts --loglevel=error --no-fund --no-audit','rm -rf node_modules ~/.npm','sed -i "0,/\\"dependencies\\": {/s//\\"dependencies\\": { \\"left-pad\\": \\"1.3.0\\",/" package.json','left-pad'),
 ('npm ci --silent','npm ci --ignore-scripts','npm ci --ignore-scripts --silent','rm -rf node_modules','sed -i "0,/\\"dependencies\\": {/s//\\"dependencies\\": { \\"left-pad\\": \\"1.3.0\\",/" package.json','left-pad'),
 ('npm ls','npm ls --all','npm ls --depth=0','[ -d node_modules ] || npm ci --ignore-scripts','',''),
 ('npm audit','npm audit','npm audit --audit-level=high --json | jq -c .metadata.vulnerabilities','[ -d node_modules ] || npm ci --ignore-scripts','',''),
 ('npm outdated','npm outdated','npm outdated --parseable | cut -d: -f2,4','[ -d node_modules ] || npm ci --ignore-scripts','',''),
]),
'jest':(dict(RHF,prepare=PNPM),[
 ('jest','npx jest --config ./scripts/jest/jest.config.js','npx jest --config ./scripts/jest/jest.config.js --silent --reporters=agent','','f=$(git ls-files "src/__tests__/useForm.test.tsx" | head -1); sed -i "0,/toEqual(/s//toEqual(4321 || /" "$f"','4321'),
 ('jest --coverage','npx jest --config ./scripts/jest/jest.config.js --coverage','npx jest --config ./scripts/jest/jest.config.js --silent --coverage --coverageReporters=text-summary','','',''),
 ('playwright install','npx --yes playwright@1.66.1 install chromium','npx --yes playwright@1.66.1 install chromium 2>&1 | tail -1','rm -rf ~/.cache/ms-playwright','',''),
]),
'python':(repo('fastapi/fastapi','@latest'),[
 ('pip install','python -m pip install -r requirements-tests.txt','python -m pip install -q -r requirements-tests.txt','rm -rf .venv ~/.cache/pip && python3 -m venv .venv','echo "not-a-real-package-4321==1" >> requirements-tests.txt','4321'),
 ('pytest -v','python -m pytest -v tests','python -m pytest -q --tb=short tests','[ -x .venv/bin/pytest ] || (python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements-tests.txt)','sed -i "0,/status_code == 200/s//status_code == 4321/" tests/test_application.py','4321'),
 ('pytest','python -m pytest tests','python -m pytest -q --no-header --tb=short tests','[ -x .venv/bin/pytest ] || (python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements-tests.txt)','sed -i "0,/status_code == 200/s//status_code == 4321/" tests/test_application.py','4321'),
 ('coverage report','python -m coverage report','python -m coverage report --skip-covered --sort=cover | tail -20','[ -f .coverage ] || (python -m coverage run -m pytest -q tests >/dev/null 2>&1; true)','',''),
]),
'rust':(repo('sharkdp/bat','@latest'),[
 ('cargo build','cargo build','cargo build -q','rm -rf target ~/.cargo/registry','echo "fn broken() -> u8 { \\"4321\\" }" >> src/lib.rs','4321'),
 ('cargo test','cargo test','cargo test -q','cargo test --no-run -q','sed -i "0,/assert_eq!(/s//assert_eq!(\\"4321\\".len(), 5); assert_eq!(/" src/config.rs','config.rs|assertion'),
 ('cargo clippy','cargo clippy','cargo clippy -q','rm -rf target','echo "fn broken() -> u8 { \\"4321\\" }" >> src/lib.rs','4321'),
 ('cargo tree','cargo tree','cargo tree --depth 1','','',''),
]),
'go':(repo('caddyserver/caddy','@latest'),[
 ('go build','go build ./...','go mod download && go build ./...','go clean -modcache -cache','echo "func broken() int { return \\"4321\\" }" >> caddy.go','4321'),
 ('go test -v','go test -v ./...','go test ./... 2>&1 | grep -v "no test files"','','sed -i "0,/func Test/s//func TestBroken(t *testing.T) { t.Fatal(\\"4321\\") }\\nfunc Test/" caddy_test.go','4321'),
]),
'java':(repo('spring-projects/spring-petclinic','@latest'),[
 ('mvn test','./mvnw test','./mvnw -q test','rm -rf ~/.m2/repository target','sed -i "0,/isEqualTo(/s//isEqualTo(4321 + /" src/test/java/org/springframework/samples/petclinic/service/ClinicServiceTests.java','4321|expected'),
 ('mvn package','./mvnw package -DskipTests','./mvnw -q -ntp package -DskipTests','rm -rf ~/.m2/repository target','echo "class Broken { int a = \\"4321\\"; }" >> src/main/java/org/springframework/samples/petclinic/PetClinicApplication.java','incompatible types'),
 ('gradle build','./gradlew build','./gradlew build -q','rm -rf ~/.gradle build','echo "class Broken { int a = \\"4321\\"; }" >> src/main/java/org/springframework/samples/petclinic/PetClinicApplication.java','incompatible types'),
]),
'docker':(repo('vercel/next.js-docker-made-here',''),[
 ('docker build','docker build .','docker build -q .','docker builder prune -af >/dev/null; docker image prune -af >/dev/null','sed -i "s/^RUN pip.*/&\\nRUN python -c \\"raise ValueError(4321)\\"/" Dockerfile','4321'),
 ('docker pull','docker pull postgres:18','docker pull -q postgres:18','docker image rm -f postgres:18 >/dev/null 2>&1; true','',''),
 ('docker inspect','docker inspect db','docker inspect db --format "{{.State.Status}} {{.NetworkSettings.Ports}}"','docker start db >/dev/null 2>&1 || docker run -d --name db -e POSTGRES_PASSWORD=x postgres:18 >/dev/null','',''),
 ('docker logs','docker logs db','docker logs --tail 20 db','docker start db >/dev/null 2>&1 || docker run -d --name db -e POSTGRES_PASSWORD=x postgres:18 >/dev/null; sleep 8','',''),
 ('apt-get install','sudo apt-get install -y ffmpeg','sudo apt-get install -y -qq ffmpeg > /dev/null','sudo apt-get remove -y --purge ffmpeg >/dev/null 2>&1; sudo apt-get autoremove -y --purge >/dev/null 2>&1; sudo apt-get update -qq','',''),
 ('apt-get, a name that is not there','sudo apt-get install -y ffmpeg-4321','sudo apt-get install -y -qq ffmpeg-4321 > /dev/null','','true','4321'),
]),
}
if 'groups' in o: print(json.dumps(list(G))); sys.exit()
if 'list' in o:
    for g,(p,R) in G.items():
        for r in R: print(f'{g}\t{r[1]}\t{r[2]}')
    sys.exit()
import tiktoken
ENC=tiktoken.get_encoding('o200k_base')
def tokens(t):      # (in pieces: one very long text takes the tokenizer minutes)
    n=0; b=''
    for l in t.splitlines(True):
        b+=l
        if len(b)>20000: n+=len(ENC.encode(b,disallowed_special=())); b=''
    return n+len(ENC.encode(b,disallowed_special=()))
E={k:v for k,v in os.environ.items() if not re.search(r'^(CI|GITHUB_ACTIONS|GITHUB_STEP_SUMMARY|FORCE_COLOR|NO_COLOR|RUNNER_\w+|CONTINUOUS_INTEGRATION|BUILD_NUMBER|RUN_ID)$|CLAUDE|AGENT',k)}
E.update(CLAUDECODE='1',AI_AGENT='claude-code',GIT_PAGER='cat',PAGER='cat',COREPACK_ENABLE_DOWNLOAD_PROMPT='0',HUSKY='0',GIT_EDITOR='true',DEBIAN_FRONTEND='noninteractive')
def sh(c,cwd,limit=1500,env=None):
    s=time.time()
    try: p=subprocess.run(['bash','-c',c],cwd=cwd,env={**E,**(env or {})},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=limit); return p.returncode,p.stdout.decode('utf-8','replace'),time.time()-s
    except subprocess.TimeoutExpired as x: return 124,(x.stdout or b'').decode('utf-8','replace'),time.time()-s
g=a[0]; P,R=G[g]; W=f'{AT}/{g}'; os.makedirs(W,exist_ok=True)
if g=='docker':
    open(W+'/Dockerfile','w').write('FROM python:3.14\nWORKDIR /app\nRUN apt-get update && apt-get install -y ffmpeg\nCOPY requirements.txt .\nRUN pip install -r requirements.txt\nCOPY . .\nCMD ["uvicorn", "main:app"]\n'); open(W+'/requirements.txt','w').write('fastapi==0.168.4\nuvicorn[standard]==0.58.0\nsqlalchemy==2.1.10\npandas==3.1.2\npillow==13.0.0\n'); open(W+'/main.py','w').write('from fastapi import FastAPI\napp = FastAPI()\n')
    sh('git init -q && git add -A && git -c user.name=a -c user.email=a@a commit -qm a',W)
elif not os.path.isdir(W+'/.git'):
    url='https://github.com/'+P['name']; ref=P['ref']
    if ref=='@latest': ref=subprocess.run(f"git ls-remote --tags --refs --sort=-v:refname {url} | sed 's|.*refs/tags/||' | grep -E '^v?[0-9]+(\\.[0-9]+)+$' | head -1",shell=True,capture_output=True,text=True).stdout.strip() or 'HEAD'
    x,t,_=sh(f'git init -q . && git remote add origin {url} && git fetch -q {"" if g in ("git","files") else "--depth 60"} origin {ref} && git checkout -q -B main FETCH_HEAD && git log -1 --format="%H %cs"',W)
    if x: print(t[-1500:]); sys.exit(1)
    print('#',P['name'],ref,t.strip().split('\n')[-1],flush=True)
if g=='git': sh("git fetch -q origin '+refs/heads/*:refs/remotes/origin/*'",W)
if P.get('prepare'):
    x,t,_=sh(P['prepare'],W)
    if x: print(t[-2500:]); sys.exit(1)
env={'PATH':f'{W}/.venv/bin:'+E['PATH'],'VIRTUAL_ENV':W+'/.venv'} if g=='python' else {}
if g=='github':     # the newest failed run, and the newest merged pull request with a real diff
    for r in ('vuejs/core','vitejs/vite','withastro/astro','facebook/react'):
        x,t,_=sh(f"gh run list -R {r} -s failure -L 1 --json databaseId -q '.[0].databaseId'",W)
        if x==0 and t.strip().isdigit(): env.update(RUN=t.strip(),R=r); break
    x,t,_=sh("gh pr list -R vuejs/core -s merged -L 30 --json number,changedFiles,additions -q '[.[]|select(.changedFiles>3 and .changedFiles<30)][0].number'",W); env['PR']=t.strip(); print('#',env,flush=True)
CLEAN='git checkout -q . 2>/dev/null; git clean -fdq -e node_modules -e .venv -e target -e .coverage -e build 2>/dev/null; true'
for id,loud,quiet,before,breaks,why in R:
    if o.get('only','') not in id: continue
    row=dict(group=g,id=id,loud=loud,quiet=quiet,project=P['name'])
    for way,c in (('loud',loud),('quiet',quiet)):
        sh(CLEAN,W)
        if before:
            x,t,_=sh(before,W,env=env)
            if x: print('#   before:',t[-400:],flush=True)
        x,t,s=sh(c,W,env=env); row.update({way+'_tokens':tokens(t),way+'_chars':len(t),way+'_lines':t.count('\n'),way+'_exit':x}); 
        if 'show' in o or x not in (0,): print('\n'.join('#   '+l[:200] for l in t.split('\n')[-6:]),flush=True)
    if breaks:
        sh(CLEAN,W); before and sh(before,W,env=env); sh(breaks,W,env=env); x,t,s=sh(quiet,W,env=env); row.update(broken_exit=x,broken_tokens=tokens(t),says_why=bool(re.search(why,t)))
        if not row['says_why'] or x==0: print('\n'.join('#   broken: '+l[:200] for l in t.split('\n')[-10:]),flush=True)
        sh(CLEAN,W)
    print('S',json.dumps(row,ensure_ascii=False),flush=True)
print('M',json.dumps(dict(group=g,system=subprocess.run('. /etc/os-release 2>/dev/null; echo $PRETTY_NAME; git --version; node -v; docker --version 2>/dev/null',shell=True,capture_output=True,text=True).stdout.split('\n'))),flush=True)
