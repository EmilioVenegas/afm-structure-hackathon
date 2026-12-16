# Side-group calibration with perturbed physics on Colab inside one `colab exec` (see colab_runner.py).
import subprocess, time
A = '/content/hackaton/afm14'
p = subprocess.Popen('bash /content/jobs4.sh > /content/jobs4.out 2>&1', shell=True)
pack = f'cd {A} && tar czf /content/res4.tgz runs/sg_*_hard* 2>/dev/null'
while p.poll() is None:
    time.sleep(600); subprocess.run(pack, shell=True)
    print(time.strftime('%H:%M'), subprocess.run(f'grep -c "^{{" {A}/runs/sg_null_hard.log {A}/runs/sg_group_hard.log', shell=True, capture_output=True, text=True).stdout.replace(chr(10), ' '), flush=True)
subprocess.run(pack, shell=True)
print('RUNNER-DONE', flush=True)
