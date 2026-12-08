#!/usr/bin/env python3
import json, os, pathlib, shutil, subprocess, sqlite3, sys, time
P=pathlib.Path

def read(p, default=None):
 try: return P(p).read_text().strip()
 except (OSError,ValueError): return default

def temp(d):
 try:
  f=next(P(d).glob("hwmon/hwmon*/temp1_input")); return f"{int(f.read_text())/1000:.0f}°C"
 except (OSError,ValueError,StopIteration): return "—"

cpu="—"; ram=[]
for h in P("/sys/class/hwmon").glob("hwmon*"):
 name=read(h/"name")
 if name=="k10temp": cpu=temp(h.parent) if False else read(h/"temp1_input")
 if name=="spd5118":
  v=read(h/"temp1_input"); ram.append("—" if v is None else f"{int(v)/1000:.0f}°C")
if cpu!="—" and cpu is not None: cpu=f"{int(cpu)/1000:.0f}°C"
else: cpu="—"
gpus={"0x743f":("GPU dedicada","dgpu"),"0x1681":("GPU integrada","igpu")}; values={}
for card in P("/sys/class/drm").glob("card[0-9]*"):
 dev=card/"device"; ident=read(dev/"device")
 if ident in gpus:
  key=gpus[ident][1]
  if key=="dgpu":
   values[key+"_temp"]="—"; values[key+"_load"]="—"
   continue
  busy=read(dev/"gpu_busy_percent"); values[key+"_temp"]=temp(dev); values[key+"_load"]=(busy+"%") if busy is not None else "—"
ssd="—"
for h in P("/sys/class/hwmon").glob("hwmon*"):
 if read(h/"name")=="nvme":
  v=read(h/"temp1_input"); ssd=f"{int(v)/1000:.0f}°C" if v else "—"; break
usage=shutil.disk_usage("/")
status=read("/sys/class/power_supply/BAT0/status","—"); cap=read("/sys/class/power_supply/BAT0/capacity","—"); power=read("/sys/class/power_supply/BAT0/power_now")
r=subprocess.run(["systemctl","--failed","--no-legend","--plain","--no-pager"],capture_output=True,text=True)
services="No disponible" if r.returncode else f"{len([x for x in r.stdout.splitlines() if x.strip()])} con fallo"
result={"cpu_temp":cpu,"ram_temp":" / ".join(ram) if ram else "—","disk_temp":ssd,"disk_free":f"{usage.free/1024**3:.0f} GiB libres","disk_used":round(100*usage.used/usage.total),"battery":cap+"%","battery_state":{"Full":"Cargada","Charging":"Cargando","Discharging":"Descargando"}.get(status,status),"battery_power":f"{int(power)/1000000:.1f} W" if status=="Discharging" and power else "Conectada" if status in ("Full","Charging") else "—","services":services,"dgpu_temp":values.get("dgpu_temp","—"),"igpu_temp":values.get("igpu_temp","—"),"dgpu_load":values.get("dgpu_load","—"),"igpu_load":values.get("igpu_load","—")}
result.update({"net_down":"—", "net_up":"—", "top_process":"Calculando…", "history_max":"Sin muestras", "history_since":"Sin muestras"})
if "--base" not in sys.argv:
 try:
  with sqlite3.connect(f"file:{pathlib.Path(os.environ.get('XDG_STATE_HOME', pathlib.Path.home() / '.local/state')) / 'victus-monitor' / 'history.sqlite3'}?mode=ro",uri=True,timeout=1) as db:
   last=db.execute("SELECT down_bps,up_bps,top_process FROM samples ORDER BY ts DESC LIMIT 1").fetchone()
   summary=db.execute("SELECT MIN(ts),MAX(cpu_temp) FROM samples WHERE ts >= ?",(time.time()-86400,)).fetchone()
  def speed(v):
   if v is None:return "—"
   return f"{v/1048576:.1f} MiB/s" if v>=1048576 else f"{v/1024:.0f} KiB/s"
  if last: result.update(net_down=speed(last[0]),net_up=speed(last[1]),top_process=last[2])
  if summary and summary[0]: result.update(history_since=time.strftime("Desde %d/%m %H:%M",time.localtime(summary[0])),history_max=f"{summary[1]:.0f}°C" if summary[1] is not None else "—")
 except (sqlite3.Error,OSError): pass
print(json.dumps(result,ensure_ascii=False))
