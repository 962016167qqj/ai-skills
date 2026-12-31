"""在干净副本用独立 XAE 构建，不激活配置、不登录设备。"""
from pathlib import Path
import argparse, tempfile, shutil, time, hashlib, json, sys
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("solution",type=Path)
p.add_argument("--port",type=int,default=851,choices=range(851,860),metavar="851..859")
p.add_argument("--platform",default="TwinCAT RT (x64)")
p.add_argument("--config",default="Release")
p.add_argument("--timeout",type=int,default=300,help="构建等待秒数，不含阻塞的 COM 调用")
args=p.parse_args()
src=args.solution.resolve(strict=True)
if src.suffix.lower()!=".sln" or args.timeout<1:p.error("请指定 .sln 和正超时")
work=src.parent
name=src.stem
tmp=Path(tempfile.mkdtemp(prefix="TC_build_"))
if tmp.is_relative_to(work):raise RuntimeError("临时目录必须在原工程外")
run="copy"
print(tmp,flush=True)
start=time.time()


import win32com.client as wc,pythoncom,time,traceback
from datetime import datetime
def call(fun,tmax=35):
 t0=time.time()
 while True:
  try:return fun()
  except pythoncom.com_error as e:
   if time.time()-t0>tmax or e.hresult not in (-2147418111,-2147417846):raise
   time.sleep(.4)
def log(*a):
 with (tmp/(run+'.log')).open('a',encoding='utf-8') as f:print(*a,file=f)
 print(*a,flush=True)
tmp.mkdir(exist_ok=True)
bd=tmp/run
assert not bd.exists()
shutil.copytree(work,bd,ignore=shutil.ignore_patterns('_CompileInfo','_Boot','*.tmc','*.~u','.vs'))
sln=(bd/(name+'.sln')).resolve()
own=False
try:
 app=f'Port_{args.port}.app'
 if list(bd.rglob(app)):raise RuntimeError('副本已有旧产物，不能验证')
 log('clean copy; no app',time.ctime())
 dte=wc.DispatchEx('TcXaeShell.DTE.15.0')
 log('COM opened after seconds',round(time.time()-start,1))
 if call(lambda:dte.Solution.IsOpen):raise Exception('Unexpected existing solution')
 own=True
 dte.SuppressUI=True
 call(lambda:dte.Solution.Open(str(sln)))
 log('solution',dte.Solution.FullName)
 if Path(call(lambda:dte.Solution.FullName)).resolve()!=sln:raise RuntimeError('打开的工程不符')
 time.sleep(15)
 build=call(lambda:dte.Solution.SolutionBuild)
 log('configuration',build.ActiveConfiguration.Name,build.ActiveConfiguration.PlatformName)
 def selected():
  cfg=build.ActiveConfiguration
  return cfg.Name==args.config and cfg.PlatformName==args.platform
 if not selected():
  for cfg in build.SolutionConfigurations:
   if cfg.Name==args.config and cfg.PlatformName==args.platform:cfg.Activate();break
 if not selected():raise RuntimeError('指定构建配置不存在')
 log('starting',args.config,args.platform)
 deadline=time.monotonic()+args.timeout
 started=time.time()
 call(lambda:build.Build(False),120)
 time.sleep(5)
 while call(lambda:build.BuildState)!=3:
  if time.monotonic()>deadline:raise TimeoutError('构建超时')
  time.sleep(4)
 log('state',build.BuildState)
 time.sleep(2)
 failures=call(lambda:build.LastBuildInfo)
 log('LastBuildInfo',failures)
 if failures!=0:raise RuntimeError("构建存在失败项目")
 apps=[x for x in bd.rglob(app) if '_Boot' in x.parts and args.platform in x.parts]
 if len(apps)!=1:raise RuntimeError(f'预期唯一的新 {app}，实际 {len(apps)} 个')
 out=apps[0]
 meta=out.stat()
 if meta.st_size<=0 or meta.st_mtime<started:raise RuntimeError('产物为空或时间早于构建')
 result=dict(source=str(src),configuration=args.config,platform=args.platform,app=str(out),bytes=meta.st_size,modified=meta.st_mtime,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),state=3,failedProjects=failures)
 (tmp/'verified.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
 log('VERIFIED',result)
except Exception:
 log(traceback.format_exc())
 sys.exit(1)
finally:
 if own:
  try:
   if not dte.Solution.IsOpen or Path(dte.Solution.FullName).resolve()==sln:
    if dte.Solution.IsOpen:dte.Solution.Close(False)
    dte.Quit()
  except Exception:log(traceback.format_exc())

