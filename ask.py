# One model, one small code review, on whatever this machine is: how long to fetch it, how fast it reads and writes.
import json,sys,time,urllib.request,subprocess
m=sys.argv[1]; diff=open('sample.diff').read()
def post(p,d,t=900): return json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:11434'+p,json.dumps(d).encode(),{'Content-Type':'application/json'}),timeout=t))
a=time.time(); r=subprocess.run(['ollama','pull',m],capture_output=True,text=True)
if r.returncode: print(f'MODEL {m} pull failed',r.stderr[-200:].replace('\n',' ')); sys.exit()
pull=time.time()-a
q='You review code. In at most five short lines, name real bugs in this diff, most important first. No praise.\n\n'+diff
try:
    a=time.time(); d=post('/api/generate',dict(model=m,prompt=q,stream=False,think=False,options=dict(num_predict=220,num_ctx=4096,temperature=0,seed=1)))
except Exception as e: print(f'MODEL {m} failed {e}'); sys.exit()
wall=time.time()-a; s=lambda k: d.get(k,0)/1e9
print('MODEL',m,json.dumps(dict(pull_s=round(pull,1),load_s=round(s('load_duration'),1),read_tokens=d.get('prompt_eval_count'),read_tok_s=round(d.get('prompt_eval_count',0)/max(s('prompt_eval_duration'),.001),1),write_tokens=d.get('eval_count'),write_tok_s=round(d.get('eval_count',0)/max(s('eval_duration'),.001),1),wall_s=round(wall,1))))
print('SAID',m,'|',d.get('response','').strip().replace('\n',' / ')[:700])
subprocess.run(['ollama','rm',m],capture_output=True)
