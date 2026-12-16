# Hard-mode scoring on Colab inside one `colab exec` (keeps the kernel busy; no background execution on this
# plan). Trials 7-39, then trial 0 as a cross-check against the laptop run. Every 10 min the finished rows are
# packed into /content/res.tgz for download.
import subprocess, time
A = '/content/hackaton/afm14'
hard = subprocess.Popen('for t in $(seq 7 39) 0; do python hard_recovery.py score $t >> runs/hard_colab.log 2>&1; done; echo ALLDONE >> runs/hard_colab.log',
                        shell=True, cwd=A)
pack = f'cd {A} && tar czf /content/res.tgz runs/hard_row_*.json runs/hard_[0-9]*.json 2>/dev/null'
while hard.poll() is None:
    time.sleep(600)
    subprocess.run(pack, shell=True)
    rows = subprocess.run(f'ls {A}/runs/hard_row_*.json 2>/dev/null | wc -l', shell=True, capture_output=True, text=True).stdout.strip()
    print(time.strftime('%H:%M'), 'hard rows', rows, flush=True)
subprocess.run(pack, shell=True)
print('RUNNER-DONE', flush=True)
