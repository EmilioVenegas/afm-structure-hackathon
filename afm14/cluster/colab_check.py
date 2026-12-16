# usage: colab exec -s afm -f afm14/cluster/colab_check.py   (progress of the Colab jobs)
import subprocess
print(subprocess.run("cd /content/hackaton/afm14; echo hard rows: $(ls runs/hard_row_*.json 2>/dev/null | wc -l); grep -c ALLDONE runs/hard_colab.log; cat runs/jobs2.log 2>/dev/null; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader",
                     shell=True, capture_output=True, text=True).stdout)
