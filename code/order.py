import sys,json
from qiskit import QuantumCircuit
from qiskit_quantuminspire.qi_provider import QIProvider
from qiskit_quantuminspire import cqasm
from compute_api_client import ApiClient
b=QIProvider().get_backend(sys.argv[1])
def mk(n,m,x):
    c=QuantumCircuit(n,len(m)); c.x(x)
    for cb,q in enumerate(m): c.measure(q,cb)
    return c
T=[("q0=1, b0<-q1 b1<-q0, expect 10",mk(2,[1,0],0),"10"),("q2=1 of 3, b0<-q2 only, expect 1",mk(3,[2],2),"1"),("control b_i<-q_i q0=1 expect 01",mk(2,[0,1],0),"01")]
j=b.run([t[1] for t in T],shots=200); r=j.result(timeout=550); print("batch",j.batch_job_id)
for i,t in enumerate(T): print(t[0],"| raw api:",j.circuits_run_data[i].results.results,"| get_counts:",r.get_counts(i))
print(cqasm.dumps(T[0][1]))
