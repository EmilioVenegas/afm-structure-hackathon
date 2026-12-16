# Runs the Colab jobs inside one `colab exec` so the CLI connection keeps the VM alive (no background
# execution on this plan). Hard-mode scoring (trials 0, 7-39) and colab_jobs2.sh run concurrently;
# every 10 min a results tarball is written to /content/res.tgz for download.
import subprocess, time
A = '/content/hackaton/afm14'
hard = subprocess.Popen('for t in 0 $(seq 7 39); do python hard_recovery.py score $t >> runs/hard_colab.log 2>&1; done; echo ALLDONE >> runs/hard_colab.log',
                        shell=True, cwd=A)
jobs2 = subprocess.Popen('bash /content/jobs2.sh > /content/jobs2.out 2>&1', shell=True)
while hard.poll() is None or jobs2.poll() is None:
    time.sleep(600)
    subprocess.run(f'cd {A} && tar czf /content/res.tgz runs/hard_row_*.json runs/hard_[0-9]*.json runs/tip_*.json runs/h1_* runs/jobs2.log 2>/dev/null', shell=True)
    rows = subprocess.run(f'ls {A}/runs/hard_row_*.json 2>/dev/null | wc -l', shell=True, capture_output=True, text=True).stdout.strip()
    tips = subprocess.run(f'cat {A}/runs/jobs2.log 2>/dev/null | wc -l', shell=True, capture_output=True, text=True).stdout.strip()
    print(time.strftime('%H:%M'), 'hard rows', rows, '| jobs2 lines', tips, flush=True)
subprocess.run(f'cd {A} && tar czf /content/res.tgz runs/hard_row_*.json runs/hard_[0-9]*.json runs/tip_*.json runs/h1_* runs/jobs2.log 2>/dev/null', shell=True)
print('RUNNER-DONE', flush=True)
