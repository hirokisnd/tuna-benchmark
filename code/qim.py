"""Run Metriq (metriq-gym) benchmark circuits on Quantum Inspire hardware, one polite batch at a time.
Stages: prepare <device> | run <executor> <device> | score <executor> <device>; executor: aer | qx | hw"""
import sys, json, time, pickle, argparse, os, datetime as dt
from pathlib import Path
import rustworkx as rx, requests
from qiskit import transpile, qpy
from qiskit.transpiler import CouplingMap
from qbraid.runtime import QuantumDevice, TargetProfile, GateModelResultData
from qbraid.programs import ExperimentType, ProgramSpec
from qiskit import QuantumCircuit
from metriq_gym.qplatform import device as qd
from metriq_gym.run import setup_benchmark
from metriq_gym.constants import JobType
from metriq_gym.schema_validator import validate_and_create_model
API="https://api.quantum-inspire.com/backend_types/"
SEED=20261225
CFG={
 "bseq":{"benchmark_name":"BSEQ","shots":1000},
 "mirror_8q_4l":{"benchmark_name":"Mirror Circuits","width":8,"num_layers":4,"two_qubit_gate_prob":.5,"two_qubit_gate_name":"CNOT","shots":1000,"num_circuits":10,"seed":SEED},
 "mirror_8q_64l":{"benchmark_name":"Mirror Circuits","width":8,"num_layers":64,"two_qubit_gate_prob":.5,"two_qubit_gate_name":"CNOT","shots":1000,"num_circuits":10,"seed":SEED},
 "wit_7q":{"benchmark_name":"WIT","num_qubits":7,"shots":8192},
 "qft_4q":{"benchmark_name":"Quantum Fourier Transform","shots":1000,"num_qubits":4,"max_circuits":3,"method":1,"use_midcircuit_measurement":False},
 "qft_8q":{"benchmark_name":"Quantum Fourier Transform","shots":1000,"num_qubits":8,"max_circuits":3,"method":1,"use_midcircuit_measurement":False},
}
def info(name):
    return next(b for b in requests.get(API,timeout=30).json()["items"] if b["name"]==name)
class Rec:  # placeholder job
    def __init__(s,i): s.id=i
class QIDevice(QuantumDevice):
    def __init__(s,b,backend):
        super().__init__(TargetProfile(device_id=b["name"],simulator=False,experiment_type=ExperimentType.GATE_MODEL,
            num_qubits=b["nqubits"],program_spec=ProgramSpec(QuantumCircuit),provider_name="quantuminspire"))
        s.b=b; s._backend=backend; s.rec=[]
    def status(s):
        from qbraid.runtime import DeviceStatus; return DeviceStatus.ONLINE
    def transform(s,x): return x
    def apply_runtime_profile(s,x): return x
    def submit(s,x,shots=None,**k):
        out=[]
        for c in (x if isinstance(x,list) else [x]):
            t=transpile(c,s._backend,optimization_level=2,seed_transpiler=SEED,num_processes=1)
            s.rec.append((t,shots,c.num_clbits,c.count_ops().get("cx",0))); out.append(Rec(str(len(s.rec)-1)))
        return out if isinstance(x,list) else out[0]
@qd.connectivity_graph.register
def _(d:QIDevice): return qd.coupling_map_to_graph(CouplingMap([tuple(e) for e in d.b["topology"]]))
def bench(cfg):
    p=validate_and_create_model(dict(cfg)); return setup_benchmark(argparse.Namespace(),p,JobType(cfg["benchmark_name"]))
def two(c): return sum(n for g,n in c.count_ops().items() if g in("cz","cx","swap"))
def prepare(dev):
    from qiskit_quantuminspire.qi_provider import QIProvider
    b=info(dev); d=Path(dev); d.mkdir(exist_ok=True); be=QIProvider().get_backend(dev); tot=0
    for n,cfg in CFG.items():
        q=QIDevice(b,be); h=bench(cfg); data=h.dispatch_handler(q)
        with open(d/f"{n}.qpy","wb") as f: qpy.dump([r[0] for r in q.rec],f)
        pickle.dump((data,[r[1] for r in q.rec]),open(d/f"{n}.pkl","wb")); tot+=len(q.rec)
        print(n,"circuits",len(q.rec),"2q gates",sorted({two(r[0]) for r in q.rec})[:6],"max",max(two(r[0]) for r in q.rec),"depth",max(r[0].depth() for r in q.rec))
    print("total circuits",tot)
def load(dev,n):
    cs=qpy.load(open(f"{dev}/{n}.qpy","rb")); data,shots=pickle.load(open(f"{dev}/{n}.pkl","rb")); return cs,data,shots
def run(ex,dev,budget=560,gap=30):
    t0=time.time(); f=Path(f"{dev}/{ex}.json"); R=json.loads(f.read_text()) if f.exists() else {}
    todo=[(n,i,c,s) for n in CFG for cs,_,sh in [load(dev,n)] for i,(c,s) in enumerate(zip(cs,sh)) if f"{n}/{i}" not in R]
    if ex=="aer":
        from qiskit_aer import AerSimulator
        sim=AerSimulator(seed_simulator=1)
        for n,i,c,s in todo:
            R[f"{n}/{i}"]={"counts":{k.replace(" ",""):v for k,v in sim.run(c,shots=s).result().get_counts().items()}}
        f.write_text(json.dumps(R)); return
    from qiskit_quantuminspire.qi_provider import QIProvider
    bname="QX emulator" if ex=="qx" else dev
    be=QIProvider().get_backend(bname)
    pend=Path(f"{dev}/{ex}.pending")
    if pend.exists(): print("unresolved batch, stop:",pend.read_text()); return
    while todo:
        n,s=todo[0][0],todo[0][3]; B=[x for x in todo if x[0]==n and x[3]==s][:5]
        while (st:=info(bname)["status"])!="idle":
            if time.time()-t0>budget-60 or st=="offline": print("busy/offline, yielding",st,len(todo),"left"); return
            time.sleep(20)
        if time.time()-t0>budget-300 and ex=="hw": print("time budget",len(todo),"left"); return
        ts=time.time(); P=[physical(x[2]) for x in B]; j=be.run([p[0] for p in P],shots=min(s,2048) if ex=="qx" else s)
        pend.write_text(json.dumps({"batch":j.batch_job_id,"jobs":[c.job_id for c in j.circuits_run_data],"keys":[f"{x[0]}/{x[1]}" for x in B]}))
        r=j.result(timeout=max(60,budget-(time.time()-t0)))
        for k,(nn,i,c,_) in enumerate(B):
            if r.results[k].success:
                R[f"{nn}/{i}"]={"counts":logical(r.get_counts(k),P[k][1],c.num_qubits),"physical_counts":r.get_counts(k),"clbit_to_qubit":P[k][1],"job":j.circuits_run_data[k].job_id,"batch":j.batch_job_id,"utc":dt.datetime.now(dt.timezone.utc).isoformat()}
            else: print("FAILED",nn,i,r.results[k].status); 
        f.write_text(json.dumps(R)); pend.unlink()
        print(n,[x[1] for x in B],round(time.time()-ts),"s",flush=True)
        if any(f"{x[0]}/{x[1]}" not in R for x in B): return
        todo=[x for x in todo if f"{x[0]}/{x[1]}" not in R]
        if ex=="hw": time.sleep(gap)
    print("all done")
def physical(c):
    """Quantum Inspire returns bits indexed by physical qubit, not by the assigned classical bit.
    Measure qubit q into bit q (register as wide as the device) so both conventions agree; return clbit->qubit map."""
    m={}; o=QuantumCircuit(c.num_qubits,c.num_qubits,name=c.name)
    for i in c.data:
        q=[c.find_bit(x).index for x in i.qubits]
        if i.operation.name=="measure":
            b=c.find_bit(i.clbits[0]).index; assert b not in m and q[0] not in m.values(); m[b]=q[0]; o.measure(q[0],q[0])
        else:
            assert not i.clbits; o.append(i.operation,q)
    assert sorted(m)==list(range(c.num_clbits)); return o,m
def logical(counts,m,n):
    out={}
    for k,v in counts.items():
        k=k.replace(" ","").zfill(n); assert len(k)==n
        j="".join(k[n-1-m[b]] for b in reversed(range(len(m)))); out[j]=out.get(j,0)+v
    return out
def score(ex,dev):
    R=json.loads(Path(f"{dev}/{ex}.json").read_text()); out={}
    for n,cfg in CFG.items():
        cs,data,sh=load(dev,n)
        if any(f"{n}/{i}" not in R for i in range(len(cs))): print(n,"incomplete"); continue
        rd=[GateModelResultData(measurement_counts=R[f"{n}/{i}"]["counts"]) for i in range(len(cs))]
        r=bench(cfg).poll_handler(data,rd,[]); out[n]=r.model_dump(); print(n,json.dumps(out[n]))
    Path(f"{dev}/{ex}_scores.json").write_text(json.dumps(out,indent=1))
if __name__=="__main__":
    a=sys.argv; {"prepare":lambda:prepare(a[2]),"run":lambda:run(a[2],a[3]),"score":lambda:score(a[2],a[3])}[a[1]]()
