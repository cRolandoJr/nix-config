#!/usr/bin/env python3
import json,os,pathlib,sqlite3,subprocess,sys,time
P=pathlib.Path
base=P(__file__).resolve().parent
state=P(os.environ.get("XDG_STATE_HOME", P.home()/".local/state"))/"victus-monitor"
state.mkdir(parents=True, exist_ok=True)
db=sqlite3.connect(state/"history.sqlite3")
db.execute("CREATE TABLE IF NOT EXISTS samples (ts REAL NOT NULL, cpu_temp REAL, cpu_load REAL, gpu_temp REAL, igpu_temp REAL, ssd_temp REAL, down_bps REAL, up_bps REAL, top_process TEXT)")
db.execute("CREATE INDEX IF NOT EXISTS samples_ts ON samples(ts)")
db.commit()
hz=os.sysconf("SC_CLK_TCK")

def proc_sample():
 result={}
 for x in P("/proc").iterdir():
  if not x.name.isdigit(): continue
  try:
   stat=(x/"stat").read_text(); name=stat[stat.find("(")+1:stat.rfind(")")]; f=stat[stat.rfind(")")+2:].split(); result[x.name]=(int(f[19]),int(f[11])+int(f[12]),name)
  except (OSError,ValueError,IndexError): pass
 return result

def cpu_sample():
 fields=[int(x) for x in P("/proc/stat").read_text().splitlines()[0].split()[1:]]
 return sum(fields[:8]),fields[3]+fields[4]

def net_sample():
 try:
  lines=P("/proc/net/route").read_text().splitlines()[1:]; interface=next(r.split()[0] for r in lines if r.split()[1]=="00000000"); path=P("/sys/class/net")/interface/"statistics"; return interface,int((path/"rx_bytes").read_text()),int((path/"tx_bytes").read_text())
 except (OSError,IndexError,ValueError,StopIteration): return None

def num(s):
 try:return float(s.replace("°C",""))
 except (ValueError,AttributeError):return None

prevproc=proc_sample(); prevcpu=cpu_sample(); prevnet=net_sample(); prevtime=time.monotonic()
while True:
 time.sleep(5)
 now=time.time(); tick=time.monotonic(); dt=tick-prevtime; curproc=proc_sample(); curcpu=cpu_sample(); curnet=net_sample()
 candidates=[]
 for pid,(start,ticks,name) in curproc.items():
  old=prevproc.get(pid)
  if old and old[0]==start and ticks>=old[1]: candidates.append(((ticks-old[1])/hz/dt*100,name))
 top=max(candidates,default=(0,"—")); top_text=f"{top[1]} · {top[0]:.0f}% CPU" if top[0]>=1 else "Sin carga destacada"
 total=curcpu[0]-prevcpu[0]; idle=curcpu[1]-prevcpu[1]; load=100*(total-idle)/total if total>0 else None
 down=up=None
 if curnet and prevnet and curnet[0]==prevnet[0]: down=max(0,curnet[1]-prevnet[1])/dt; up=max(0,curnet[2]-prevnet[2])/dt
 try:
  m=json.loads(subprocess.check_output([sys.executable,str(base/"metrics.py"),"--base"],text=True,timeout=4))
  with db:
   db.execute("INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?)",(now,num(m["cpu_temp"]),load,num(m["dgpu_temp"]),num(m["igpu_temp"]),num(m["disk_temp"]),down,up,top_text))
   db.execute("DELETE FROM samples WHERE ts < ?",(now-86400,))
 except (OSError,ValueError,subprocess.SubprocessError,sqlite3.Error) as e: print("collector:",e,flush=True)
 prevproc,prevcpu,prevnet,prevtime=curproc,curcpu,curnet,tick
