# Reproducible Kubernetes Worker-Pod crash & recovery test (Fase 8)
$ErrorActionPreference = "Stop"

$BatchDir = "data\run_500_seed_42"
$RunId = "run-k8s-fault-$(Get-Date -Format 'yyyyMMddHHmmss')"

Write-Host "1. Generating 500 XML documents and sequential reference..."
.\.venv\Scripts\python.exe -m generator.generate --count 500 --seed 42 --output $BatchDir
.\.venv\Scripts\python.exe -m sequential.main --input $BatchDir

Write-Host "2. Scaling Worker deployment to 2 replicas in namespace xml-parallel..."
kubectl scale deployment/worker --replicas=2 -n xml-parallel
kubectl rollout status deployment/worker -n xml-parallel --timeout=90s

$MasterPod = (kubectl get pods -n xml-parallel -l app=master -o jsonpath="{.items[0].metadata.name}").Trim()
Write-Host "3. Copying batch into master pod ($MasterPod)..."
kubectl exec -n xml-parallel $MasterPod -- rm -rf /tmp/fault_batch
kubectl cp $BatchDir "xml-parallel/${MasterPod}:/tmp/fault_batch"

Write-Host "4. Starting Master execution ($RunId) in background..."
$MasterJob = Start-Job -ScriptBlock {
    param($Pod, $Run)
    kubectl exec -n xml-parallel $Pod -- python -m master.main --input /tmp/fault_batch --output /tmp/fault_batch/k8s_fault_results.json --run-id $Run --timeout 180 2>&1
} -ArgumentList $MasterPod, $RunId

Start-Sleep -Seconds 2
$VictimWorker = (kubectl get pods -n xml-parallel -l app=worker -o jsonpath="{.items[0].metadata.name}").Trim()
Write-Host "5. Deleting Worker pod mid-flight: $VictimWorker"
kubectl delete pod $VictimWorker -n xml-parallel

Write-Host "6. Waiting for Kubernetes replacement and Master completion..."
$ErrorActionPreference = "Continue"
$MasterJob | Wait-Job | Receive-Job
$MasterJob | Remove-Job
$ErrorActionPreference = "Stop"

kubectl rollout status deployment/worker -n xml-parallel --timeout=90s
kubectl get pods -n xml-parallel

Write-Host "7. Copying consolidated results back and comparing with sequential reference..."
kubectl cp "xml-parallel/${MasterPod}:/tmp/fault_batch/k8s_fault_results.json" "$BatchDir\k8s_fault_results.json"

.\.venv\Scripts\python.exe -c @"
import json
from pathlib import Path
batch = Path(r'$BatchDir')
seq = json.loads((batch / 'sequential_results.json').read_text(encoding='utf-8'))
dist = json.loads((batch / 'k8s_fault_results.json').read_text(encoding='utf-8'))
assert dist['processed_documents'] == seq['processed_documents'] == 500
assert dist['failed_tasks'] == 0
assert dist['results'] == seq['results']
print(f'FAULT-TOLERANCE VERIFIED: processed={dist[\"processed_documents\"]}, valid={dist[\"valid_documents\"]}, invalid={dist[\"invalid_documents\"]}, failed={dist[\"failed_tasks\"]}, 100% match with sequential!')
"@
