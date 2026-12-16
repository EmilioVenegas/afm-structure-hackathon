# Driving Google Colab GPUs from a Linux terminal (status 2026-12-16)

Research only. Nothing was logged into, installed, or run against Colab. Every claim carries a source and date.
`UNVERIFIED` means I could not confirm it from a primary source, or only a third-party blog or a single user report supports it.
`[primary]` means a Google page or official repo. `[secondary]` means a third-party article.

---

## 1. Subscription facts

### 1.1 Does Google AI Pro include Colab?

**Yes, as monthly compute units (CUs) plus access to faster accelerators. It does not include a Colab Pro-style "background execution".**

| Fact | Source | Date |
|---|---|---|
| Colab is part of paid Google AI plans: "priority access to faster accelerators and more powerful machines". **Google AI Ultra only** gets "uninterrupted background execution and Premium GPU access". | [primary] [Google Developers Blog, "Colab is now part of your Google AI plan"](https://developers.googleblog.com/colab-is-now-part-of-your-google-ai-plan) | 2026-09-22 |
| Eligible plans include "a monthly allotment of Colab compute units, access to more powerful GPUs and TPUs, and, on higher plans, additional capabilities such as background execution". Storage-only Google One plans are excluded. | [primary] [Colab FAQ, "Colab and Google AI plans"](https://research.google.com/colaboratory/faq.html#colab-and-google-ai-plans) (read 2026-12-16) | current |
| **Google AI Pro = 200 CUs/month.** The Google One page says "Google AI Pro members get 200 CCUs". "CCU" is Colab's older name for CU. | [primary] [Google One Help, "Use Google AI Pro benefits"](https://support.google.com/googleone/answer/14534406?hl=en) | current |
| AI Plus 50, Ultra (5x) 1,000, Ultra (20x) 2,000 CUs/month. | [secondary] [note.com, 2026-11-17](https://note.com/fuukeitaro/n/n876862dfcb6d?hl=en). It cites Google's plan page, which I could not render. **UNVERIFIED as primary.** | 2026-11-17 |
| A real AI Pro account on 2026-12-13 showed 200 CU/month and GPU options T4, L4, A100, G4. An A100 request returned HTTP 503 and an L4 came up. | [secondary, single user] [xpy.me](https://xpy.me/en/posts/tech/google-colab-cli-ssh). **UNVERIFIED for your account.** | 2026-12-13 |
| Colab-native plans, US prices: Pro $9.99 for 100 CU, Pro+ $49.99 for 600 CU. They stack with a Google AI plan into one CU balance. | [secondary] [Fastero](https://fastero.com/blog/colab-compute-units) and [Android Authority 2026-09-25](https://www.androidauthority.com/google-ai-plans-premium-colab-benefits-3715703/). The note.com article says Pro+ 500, so the Pro+ figure is **UNVERIFIED**. The stacking rule is in the Colab FAQ [primary]. | 2026-09 to 12 |
| CUs expire 90 days after grant. At zero CUs you fall back to free-tier rules, and a running job can be terminated. | [primary] Colab FAQ ("Paid users whose compute unit balance is exhausted will revert to the free-of-charge tier policies"). The 90-day expiry comes from Colab's sign-up page, quoted by [Fastero](https://fastero.com/blog/colab-compute-units) [secondary]. | current |

### 1.2 Trial and student caveat (check first)

- The Colab FAQ says the benefits are **"not included during a free trial of a Google One plan (such as a promotional or extended free trial)"** [primary: FAQ; also [Google One benefit restrictions](https://support.google.com/googleone/answer/16105039): "Not available to Google One trial memberships"].
- Google's student help page lists three offers: a 12-month AI **Plus** trial (not in the US), a **discounted paid** AI Pro plan, and a discounted AI Pro + YouTube Premium bundle. The two Pro offers are open to non-US students and to the US only in the bundle, per its eligibility lines ([Google One student offer help](https://support.google.com/googleone/answer/17422238?hl=en)). Secondary sources and a Google blog headline describe a **free 12-month AI Pro for US college students (claim by 2026-12-31)** ([startupcredits.fyi](https://startupcredits.fyi/blog/gemini-for-students/), [blog.google](https://blog.google/innovation-and-ai/products/gemini-app/student-offer-google-ai/)). I did not read the blog.google page itself, so the exact offer for Emilio is **UNVERIFIED**.
- If Emilio's Pro came from a free or promotional student year, **Colab CUs are probably not granted** (FAQ rule above). Check Colab, Settings, Subscription, or run `colab usage` (see section 5.1). A discounted *paid* student plan should count as paid, but no source says so explicitly (**UNVERIFIED**).
- Google AI Pro is also not shared automatically with a family group unless you are the plan manager. Colab is "Available to Google One family plan managers" ([restrictions page](https://support.google.com/googleone/answer/16105039)).
- Availability is limited to supported countries (the list on the restrictions page includes Germany, the US, the UK and about 60 others).

### 1.3 GPUs, rates and session limits

- **GPUs.** Google names none for AI Pro. The CLI lists T4, L4, G4, H100, A100 and TPU v5e1/v6e1 as selectable, and says "accelerator availability is tier-gated; most accounts can only get CPU" ([colab-operator SKILL.md](https://github.com/googlecolab/google-colab-cli/blob/main/skills/colab-operator/SKILL.md) [primary]). Since Aug 2026 H100 and G4 are reportedly Pro+ only ([Fastero](https://fastero.com/blog/colab-compute-units) [secondary]). The user report above shows G4 selectable on AI Pro, so this is **UNVERIFIED**. Expect T4/L4 to be reliable and A100 to be intermittent. Fastero also reports more than 30 issue-tracker complaints since about 20 Nov 2026 of "selected GPU not available" ([secondary](https://fastero.com/blog/colab-compute-units)).
- **CU burn rates.** Google publishes none, and rates changed in Oct and Nov 2026. Measured values [secondary, Fastero]: T4 1.07 to 1.2 CU/h, L4 1.54 to 1.94 (2.73 on one user's account on 2026-12-13), A100-40GB 5.3 to about 7, G4 about 9 to 10, H100 about 18. **200 CU is therefore about 165 to 185 h of T4, about 75 to 130 h of L4, or about 28 to 38 h of A100-40GB.** Run `colab usage` to see your live rate.
- **Session limits** ([primary, Colab FAQ](https://research.google.com/colaboratory/faq.html#resource-limits)):
  - Notebooks run "at most 12 hours" in general.
  - Pro+ gets up to 24 h of continuous execution with sufficient CUs.
  - Idle runtimes time out. "Idle timeouts only apply if code execution terminates."
  - Google publishes no idle timeout and says the limits fluctuate.
  - All allocations "can be interrupted/removed at any time" (maintainer reply, [CLI discussion #219](https://github.com/googlecolab/google-colab-cli/discussions/219), 2026-11-15), but he also says he "regularly run[s] background-ish code via colab-cli for hours".
  - **A 1 to 6 h job fits under 12 h. There is no guarantee for AI Pro.**
- **Background execution** (tab closed) is Pro+ or Ultra only. AI Pro does not have it ([Google blog 2026-09-22](https://developers.googleblog.com/colab-is-now-part-of-your-google-ai-plan)). With the CLI there is no tab, so Colab decides liveness from "live connections to the VM" ([maintainer, CLI issue #160](https://github.com/googlecolab/google-colab-cli/issues/160), 2026-10-01). **Keep the `colab exec` or `colab ssh` connection open for the whole job.** A laptop that sleeps or drops its connection can lose the VM.
- **ToS for SSH and remote control** ([Colab FAQ, "Which activities are restricted"](https://research.google.com/colaboratory/faq.html#disallowed-activities) [primary], [ToS v6, 2026-08-13](https://research.google.com/colaboratory/tos_v6.html)):
  - SSH shells and remote desktops are disallowed only on runtimes "running free of charge, without a positive Colab compute unit balance". With a positive CU balance on a paid plan, SSH is not on the restricted list. The CLI's own `colab ssh` is Google-built.
  - Disallowed on all runtimes: file hosting or web service offerings, torrents or P2P, "connecting to remote proxies", crypto mining, DoS, password cracking, multi-account abuse, deepfakes, and containerization to circumvent anti-abuse.
  - The ToS also bars sharing your account and giving third parties access to Colab.
  - Reaching a runtime only via the official CLI with your own account is the plainest reading of the rules.

---

## 2. Options table

| Method | Works in Dec 2026? | ToS status | Unavoidable manual step | Agent can drive it? | Links |
|---|---|---|---|---|---|
| **Official `google-colab-cli`** (`colab new/exec/run/upload/download/ssh/stop/usage`). PyPI 0.8.1, released 2026-12-05. Linux and macOS only, Python >= 3.12. | **Yes.** Active development (a changelog entry per week in Nov and Dec 2026). Open problems: assignment revocations (issue #364, below), GPU capacity 503s. | Official Google tool. The README points to the Colab ToS. SSH needs a positive CU balance. | **One-time OAuth consent**: the CLI prints a URL, you sign in anywhere and paste the code back. Needs an unlocked OS keyring (Secret Service or KWallet), or use `--auth adc` via gcloud. Billing and plan are set up in the browser. | **Yes.** Designed for agents: it ships a `colab-operator` skill (`colab skill` prints it). `colab exec` propagates exit codes. The agent must never run interactive `repl`, `auth` or `drivemount`. | [repo](https://github.com/googlecolab/google-colab-cli), [PyPI](https://pypi.org/project/google-colab-cli/), [Google blog 2026-06-05](https://developers.googleblog.com/en/introducing-the-google-colab-cli), [SKILL.md](https://github.com/googlecolab/google-colab-cli/blob/main/skills/colab-operator/SKILL.md) |
| **`colab ssh` (inside the CLI)**: one-shot `colab ssh -s NAME -- CMD`, interactive shell, or `--proxy-mode` as an OpenSSH `ProxyCommand` (VS Code Remote-SSH, plain `ssh`). | **Yes on 0.8.1.** It broke with HTTP 403 from 2026-12-02 (issue #320) until the Origin-header fix on 2026-12-04, included in 0.8.1 (2026-12-05, **inferred** from the dates). The 429 session limit depends on the plan. | Allowed with a positive CU balance. Official feature. | Same OAuth as above. An ed25519 or ecdsa key is needed (RSA is rejected). | **Yes**, via `-- CMD` with `</dev/null`. scp/rsync over the ProxyCommand: **UNVERIFIED**. | [06_ssh_access.md](https://raw.githubusercontent.com/googlecolab/google-colab-cli/main/docs/06_ssh_access.md), [issue #320](https://github.com/googlecolab/google-colab-cli/issues/320) |
| **Official remote MCP server** `https://colaboratory.googleapis.com/mcp` (10 tools: `create_runtime`, `execute_code`, `get_runtime`, ...) and the REST API. | **Yes**, per Google's reference page (2026-11 to 12) and [Sulat 2026-12-03](https://news.sulat.com/2026/12/03/colab-coding-agents). `execute_code` is cut off after 600 s but you can reattach with the same `executionId`. Text output only. | Official API. | Needs a Google Cloud project with the Colab MCP API enabled and a token with the `colaboratory` scope. Sulat got a 403 without a quota project. `get_subscription` documents only "free, Pro or Pro+", so recognition of AI-plan accounts is **UNVERIFIED**. | Yes (Claude Code can attach a bearer token with `headersHelper`). More setup than the CLI. | [MCP reference](https://developers.google.com/colab/api/reference/mcp), [REST ref](https://developers.google.com/colab/api/reference/rest) |
| **`colab-mcp` (local MCP server)** | Works as designed (repo 2026-10-24, 1.9k stars). | Official. | Needs a Colab **browser tab** open on the same machine and a click to connect. The MCP then edits and runs notebook cells through that tab. | **Partly.** Not headless. The agent cannot start the tab. | [repo](https://github.com/googlecolab/colab-mcp) |
| **Colab VS Code extension** (Google, v0.9.7, 2026-10-01) | Works. Auth, Drive mount, upload, terminal and server-removal commands exist. | Official. | Browser sign-in. Interactive "Select Kernel > Colab" picking. **No CLI or headless mode** (the README lists only three command-palette commands). | **No** for unattended use. The same login can drive Remote-SSH only through the CLI's ProxyCommand. | [repo](https://github.com/googlecolab/colab-vscode), [Marketplace](https://marketplace.visualstudio.com/items?itemName=Google.colab), [Fastero review](https://fastero.com/blog/colab-vscode) |
| **Browser notebook + Drive sync with `rclone` on your laptop** | Works (it is just Drive). | Fine on the laptop side. | Mounting Drive on the runtime needs a browser consent. `colab drivemount` is interactive and cannot be run by an agent. | Laptop-side rclone yes, runtime mount no. | [Colab FAQ on Drive mount](https://research.google.com/colaboratory/faq.html) |
| **`rclone` running on the Colab runtime** | **Currently breaks sessions.** Since about 2026-12-12 every new GPU session (T4, L4) is revoked 5 to 60 s after an `rclone` process starts to download. Not seen with `curl`. Still open as of 2026-12-16 with several confirmations. | Not stated by Google. **UNVERIFIED** whether intentional. Do not rename the binary to dodge it: that could be read as circumvention. | None. | Avoid. | [issue #364](https://github.com/googlecolab/google-colab-cli/issues/364) |
| **colab-ssh** (cloudflared or ngrok tunnel started from a notebook cell) | **UNVERIFIED in 2026.** PyPI 0.3.27 dates from 2021-10-28 and the repo's last push is 2024-11-08. Fastero says "we'd leave them alone". | Worse than the CLI. "Connecting to remote proxies" is disallowed on all runtimes, and exposing services via a third-party tunnel raises the "web service offerings" and anti-abuse risk. SSH is allowed only with a positive CU balance. | You must run a notebook cell in the browser each session. | Not without a browser. | [repo](https://github.com/WassimBenzarti/colab-ssh), [PyPI](https://pypi.org/project/colab-ssh/) |
| **`jupyter_http_over_ws` / local runtime** | Works but is the wrong direction. Colab's frontend connects to a Jupyter server on **your** machine. It uses no Colab compute and Drive mount does not work. | Fine. | Browser, to click "Connect to local runtime". | No. | [local runtimes](https://research.google.com/colaboratory/local-runtimes.html) |
| **Browser Colab Terminal** (free since 2025-07-22) | Works. | Terminal is free. SSH-style remote access is subject to the paid-balance rule. | Browser only. | No. | [Fastero summary](https://fastero.com/blog/colab-terminal) |
| **Community `colab-cli` / `colabctl`-style tools** | **UNVERIFIED.** Not checked, and superseded by Google's own CLI. | n/a | n/a | n/a | n/a |

Notes:
- `colab exec` runs code in the runtime's Jupyter **kernel**. It is not a shell, but `%%bash` cells and `!cmd` lines work.
- Sulat's tests with Codex, Claude Code and opencode all ran `colab exec` successfully on a T4 ([source](https://news.sulat.com/2026/12/03/colab-coding-agents)). Codex needed its sandbox opened to `~/.config/colab-cli` and the network.

---

## 3. OpenCL on Colab GPUs (pyopencl)

- **Short answer: yes, but not out of the box.** I could not test it. The best evidence is that the NVIDIA OpenCL library is present while the ICD registration file is missing.
- [secondary, code from a research group] [PocketVina](https://github.com/BIMSBbioinfo/PocketVina) ships a Colab T4 notebook. Its setup script (commit 2026-11-02) states: "Colab has the NVIDIA driver and its OpenCL library, but **no ICD file that points to it, so without it OpenCL sees no GPU**". It installs `ocl-icd-libopencl1 clinfo` via apt and writes `/etc/OpenCL/vendors/nvidia.icd` containing the path to `libnvidia-opencl.so.1`. It searches `/usr/lib64-nvidia`, `/usr/lib/x86_64-linux-gnu` and `/usr/local/nvidia/lib64`. Source: [colab_setup.py](https://github.com/BIMSBbioinfo/PocketVina/blob/main/notebooks/colab_setup.py), [installation.md](https://github.com/BIMSBbioinfo/PocketVina/blob/main/docs/installation.md).
- A 2023 Stack Overflow report shows the same failure mode (`clGetPlatformIDs failed: PLATFORM_NOT_FOUND_KHR`, `clinfo` prints 0 platforms). The accepted answer was to reinstall the driver via apt (`purge *nvidia*`, then install `nvidia-driver-530`). That is a heavy fix and an **UNVERIFIED** one for today's images ([SO 76336964](https://stackoverflow.com/questions/76336964/opencl-not-detecting-t4-hardware-accelerator-in-colab), 2023). Do not do it unless the light fix fails.
- pyopencl PyPI wheels on Linux bundle ocl-icd and use any ICD listed in `/etc/OpenCL/vendors` ([pyopencl install docs](https://documen.tician.de/pyopencl/misc.html)). That is why writing the one-line `nvidia.icd` file should be enough. CPU fallback: `pip install pyopencl[pocl]`, which is not what you want for the simulator.
- Runtime image today: **Ubuntu 24.04 (since 2026-09-09) and Python 3.13 (since ~2026-08-25)**, per [colabtools #6087](https://github.com/googlecolab/colabtools/issues/6087) and [#6081](https://github.com/googlecolab/colabtools/issues/6081). An older image (26.07 or earlier: Ubuntu 22.04, Python 3.12) can be selected with "Change runtime version" from the Command Palette in a browser or VS Code. I found no CLI flag for this (**UNVERIFIED**).
- Exact verification the agent should run after `colab new` is in section 4.

---

## 4. `colab_setup.sh`: what it already assumes

Read from `/home/emilio/Documents/hackaton/repo/colab_setup.sh` (43 lines).

1. **Runs inside the Colab VM** under `/content`: `ROOT=/content/hackaton`, usage `!bash /content/afm-repo/colab_setup.sh`. `REPO=$(dirname $0)`, so the script's folder must hold `afm14/` and `patches/`. That means the repo has to be copied to `/content/afm-repo` first (nothing in it does the copy).
2. **Data arrives manually.** It expects `/content/download.zip` "via the Files pane" (browser). If it is missing, it only prints a warning, so a missing upload is silent until later. The CLI replacement is `colab upload`.
3. **System Python, no venv, no version pin.** It uses whatever `pip` and `python` Colab provides (now Python 3.13, numpy 2). It does `pip install -q pyopencl scikit-image h5py imageio`. It does **not** install torch, netCDF4 or RDKit. Torch is presumably preinstalled. netCDF4 and RDKit are **UNVERIFIED** as present, and the script does not touch them. A Python 3.11 venv is not created.
4. **numpy-2 compatibility patches by regex** (`np.int`, `np.float`, `np.Inf` and so on, plus `ndarray != []`). This matches the numpy-2 environment.
5. **No nvcc, no CUDA toolkit assumed.** A CPU peak-finding patch (`graph_afm_cpu_peaks.patch`) replaces CUDA code, because "a site-packages `cuda` package shadows src/cuda". It then runs `Graph-AFM/build.sh`. I could not see what `build.sh` needs (**UNVERIFIED**).
6. **Internet access** for two `git clone`s from GitHub (`SINGROUP/Graph-AFM`, `ProkopHapala/ProbeParticleModel` at a pinned commit) and `download_molecules(...)`.
7. **OpenCL assumption (line 30): "Colab GPU runtimes already expose the 'NVIDIA CUDA' platform; no apt packages needed."** This is **probably wrong as of Nov 2026** (section 3): the ICD file is missing, so `cl.get_platforms()` would raise `PLATFORM_NOT_FOUND_KHR`. The script prints platforms but does not fail when there are none. Add the ICD step from section 5 before running it (**not done by me**).
8. `set -e` and a `-q` pip install: fine for non-interactive runs. It needs `unzip`, `git`, `bash`, `sed` and `grep`, which Colab VMs have (**UNVERIFIED**, not checked on a live runtime).

---

## 5. Recommended route (official Colab CLI 0.8.1, foreground `colab exec`)

Why: it is Google's own, agent-oriented tool, needs no browser after the first login, and is explicitly allowed to run for hours. It sidesteps every ToS gray area (no tunnels, no rclone on the VM). The job runs as a **foreground kernel execution** driven from the laptop, which is the pattern the maintainer says works for hours (#219). Detached `nohup` processes were reported removed (#219, #160).

### 5.1 What the user (Emilio) does, once

Local facts I observed: `uv` at `~/.local/bin/uv`, `ssh` at `/usr/bin/ssh`, `rclone` at `/usr/bin/rclone`, an ed25519 key at `~/.ssh/id_ed25519`, system Python 3.14. **No `colab`, `gcloud` or `cloudflared` is installed.**

```bash
# 0. Confirm the paid benefit is active (browser, 1 minute):
#    https://colab.research.google.com -> Settings -> Subscription
#    must show Google AI Pro (not a free trial) and a CU balance (about 200).

# 1. Install the CLI (needs Python >= 3.12; uv fetches it if absent)
uv tool install 'google-colab-cli==0.8.1'
colab version

# 2. Make sure an unlocked OS keyring exists (the token is stored there).
#    If none is running, the CLI warns and re-prompts on EVERY command.
python3 -c "import keyring; print(keyring.get_keyring())"
#    -> should print a SecretService or KWallet backend. If it prints a fail/null backend,
#       start gnome-keyring or KWallet, or use gcloud ADC (needs gcloud, not installed):
#       gcloud auth application-default login \
#         --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
#       and then pass --auth=adc to every colab command.

# 3. One-time login: this prints a URL, open it, approve, paste the code back
colab usage
#    Expected: "Current balance: ~200 compute units / Usage rate: 0.00/hr / Active assignments: 0"
#    A balance of 0 or an error means the plan is a trial or not yet applied: stop and fix in the browser.

# 4. Dedicated SSH key for Colab (optional but cleaner than the default key)
ssh-keygen -t ed25519 -f ~/.ssh/colab_ed25519 -N ''
```

When the agent runs inside a sandbox (Codex style), allow network access and write access to `~/.config/colab-cli`.

### 5.2 What the agent does

Set once: `K=~/.ssh/colab_ed25519 ; S=afm`. Flags and defaults follow the [README](https://github.com/googlecolab/google-colab-cli) and the [SKILL](https://github.com/googlecolab/google-colab-cli/blob/main/skills/colab-operator/SKILL.md).

```bash
# 0. Read the tool's own agent instructions
colab skill

# 1. Allocate. Start with T4 (cheapest, about 1.1 CU/h). Use --gpu L4 if the job needs more VRAM.
#    A 400 means no entitlement for that GPU; a 412 or 503 means no capacity: try another.
colab new -s $S --gpu T4
colab usage                       # note the CU/h rate
colab ssh -s $S -i $K.pub -- nvidia-smi </dev/null   # confirm the GPU

# 2. OpenCL pre-flight. Register the NVIDIA ICD, then verify. Must show an NVIDIA platform.
cat > /tmp/prep_opencl.sh <<'EOF'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -qq ocl-icd-libopencl1 clinfo || { apt-get update -qq || true; apt-get install -y -qq ocl-icd-libopencl1 clinfo; }
if [ ! -f /etc/OpenCL/vendors/nvidia.icd ]; then
  lib=$(ls /usr/lib64-nvidia/libnvidia-opencl.so* /usr/lib/x86_64-linux-gnu/libnvidia-opencl.so* /usr/local/nvidia/lib64/libnvidia-opencl.so* 2>/dev/null | head -1)
  mkdir -p /etc/OpenCL/vendors
  echo "${lib:-libnvidia-opencl.so.1}" > /etc/OpenCL/vendors/nvidia.icd
fi
cat /etc/OpenCL/vendors/nvidia.icd
clinfo -l
EOF
colab ssh -s $S -i $K.pub -- bash < /tmp/prep_opencl.sh
#    If "clinfo -l" lists no NVIDIA platform:
#      a. run `ls -l /usr/lib64-nvidia /usr/lib/x86_64-linux-gnu | grep -i nvidia-opencl`
#         and look for the library;
#      b. only if it is missing, apt-install the matching libnvidia-compute-<driver version> package
#         (do NOT purge the NVIDIA driver);
#      c. if it still fails, stop the session and use a CUDA/torch port or report to Emilio.

# 3. Ship the repo and data. Tar locally, upload, extract. (colab upload takes a single file.)
cd /home/emilio/Documents/hackaton/repo
tar czf /tmp/afm-repo.tgz afm14 patches colab_setup.sh
colab upload -s $S /tmp/afm-repo.tgz /content/afm-repo.tgz
colab ssh -s $S -i $K.pub -- 'mkdir -p /content/afm-repo && tar xzf /content/afm-repo.tgz -C /content/afm-repo' </dev/null
#    The real data zip must land at /content/download.zip. Upload size limits are UNVERIFIED;
#    if it is large and the upload fails, ask Emilio to put it on Drive or on his own object
#    storage and fetch it with curl on the VM. (Do not use rclone on the VM, see section 6.)
colab upload -s $S /path/to/download.zip /content/download.zip

# 4. Setup. Use this only after patching line 30 of colab_setup.sh in the repo (or after step 2 passes).
#    Extra packages the script does not install:
colab install -s $S netCDF4 rdkit
colab ssh -s $S -i $K.pub -- 'bash /content/afm-repo/colab_setup.sh' </dev/null 2>&1 | tee /tmp/setup.log
#    Success marker: the last line printed is SETUP-DONE and the OpenCL platform line names an NVIDIA device.
#    Fallback if ssh is refused (429, no key): echo '!bash /content/afm-repo/colab_setup.sh' | colab exec -s $S --timeout 0
```

Long job. This is the part that needs care.

```bash
# job.py (local file). It runs inside the kernel. Stream stdout so Colab sees activity.
cat > /tmp/job.py <<'EOF'
import subprocess, sys
p = subprocess.Popen(
    ["bash", "-lc", "cd /content/hackaton/afm14 && bash run_night.sh"],   # <- replace with the real entry point
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for line in p.stdout:
    print(line, end="", flush=True)
sys.exit(p.wait())
EOF

# Run it from the laptop, inside tmux, with sleep inhibited. This is the "browser tab" substitute.
tmux new -d -s colabjob \
  "systemd-inhibit --what=sleep:idle --who=colab --why='colab GPU job' \
   colab exec -s afm -f /tmp/job.py --timeout 0 2>&1 | tee /tmp/job.log"
#   --timeout 0 = no idle limit (the default is 30 s of silence).
#   The exit status of colab exec equals the script's.
```

Monitoring, checkpoints, teardown:

```bash
tmux capture-pane -p -t colabjob | tail -20     # progress
colab status -s afm ; colab usage               # state and CU rate
# Pull results periodically (so a revoked VM loses at most one interval). Tar on the VM first:
colab ssh -s afm -i ~/.ssh/colab_ed25519.pub -- 'cd /content/hackaton && tar czf /content/res.tgz afm14/results' </dev/null
colab download -s afm /content/res.tgz ./res_$(date +%H%M).tgz
# End of the job:
colab download -s afm /content/res.tgz ./res_final.tgz
colab stop -s afm
colab usage      # must show: Usage rate: 0.00/hr, Active assignments: 0
```

- For a one-shot script with no manual steps, `colab run --gpu T4 script.py` does new, exec and stop in one command and writes the script's stdout to stdout ([README](https://github.com/googlecolab/google-colab-cli)). It cannot do the repo upload or ICD step, so wrap those inside the script, or use the sequence above.
- Always end with `colab stop`. Also run `colab sessions` to catch orphans (discussion [#309](https://github.com/googlecolab/google-colab-cli/discussions/309)).
- If the VM vanishes mid-run (`colab sessions` shows none), re-create it and resume from the last pulled checkpoint. Make `run_night.sh` and friends resumable and write results to files, as Fastero's [checkpoint example](https://fastero.com/blog/colab-disconnect) shows.

### 5.3 Fallbacks, in order

1. `--gpu L4` or another accelerator when T4 or A100 is unavailable (503 or 412).
2. Interactive browser Colab as a last resort: `colab url -s afm --open` attaches the Colab web UI to the CLI-created session.
3. Free alternatives outside Colab (Kaggle CLI) or a paid GPU rental, if Colab capacity stays poor. Fastero's article lists prices ([secondary](https://fastero.com/blog/colab-compute-units)).

---

## 6. Risks

1. **Plan may not grant CUs.** A free-trial or promotional AI Pro does not include Colab benefits ([FAQ](https://research.google.com/colaboratory/faq.html#colab-and-google-ai-plans)). Check `colab usage` before anything else. This is the highest-probability blocker.
2. **AI Pro has no background execution.** The job lives only as long as the laptop's `colab exec` connection. Laptop sleep, Wi-Fi drops or a closed lid kill it. Use tmux plus `systemd-inhibit` as above, and keep the laptop on mains and awake for 1 to 6 hours.
3. **Allocations can be revoked at any time** (maintainer, #219). Known recent cases: #364 (rclone, open, 2026-12-12 to 16), #219 (G4, about 23 min), #106 (token-expiry misclassified as lost session, fixed by upgrading). **Pull checkpoints regularly.**
4. **GPU capacity.** Reports of "selected GPU not available" since about 20 Nov 2026, and an A100 503 on 2026-12-13. Plan on T4 or L4.
5. **OpenCL not registered by default.** `colab_setup.sh` line 30 is probably wrong (section 4). The ICD fix is based on a third-party setup script from Nov 2026, not tested by me. If the NVIDIA OpenCL library is absent, a driver reinstall is risky.
6. **Python and library drift.** The image is Ubuntu 24.04 and Python 3.13. The setup script targets the system Python. A 3.11 venv would need a separate torch install (`uv venv --python 3.11 /content/venv`, then `uv pip install --python /content/venv/bin/python torch ...`). Wheel availability for pyopencl, RDKit and netCDF4 on 3.13 is **UNVERIFIED** (not checked).
7. **Auth friction for an agent.** The first OAuth step is human. The refresh token lives in the OS keyring. A locked keyring causes repeated prompts. A stolen token has the `colaboratory` scope, so keep the agent sandbox's `~/.config/colab-cli` private (the CLI now writes it 0600).
8. **ToS.** Official CLI plus SSH on a positive balance is within the published rules. Do not: use third-party tunnels or proxies, rename binaries to avoid detection (a comment in #364 suggests this; do not do it), share the account or runtime with others, or run anything that looks like file hosting or a web service. At zero CUs the account reverts to free-tier rules (no SSH), and a running job can be terminated.
9. **Upload limits.** The large `download.zip` may not upload cleanly. Actual limits for `colab upload` are **UNVERIFIED**. The MCP reference mentions 50 MB per request chunk for its own HTTP API.
10. **Fast-moving tool.** Colab CLI 0.8.1 is one week old. Behavior changed three times in two weeks (SSH 403, Origin header, rclone revocations). Pin the version and re-read the [CHANGELOG](https://github.com/googlecolab/google-colab-cli/blob/main/CHANGELOG.md) before a long run.
11. **CU budget.** 200 CU gives about 165 to 185 T4 hours at 1.1 to 1.2 CU/h, but a run on an A100 would use it up in about 28 to 38 hours. The CU rate rose in late Oct 2026 and again around 24 Nov (users, [secondary](https://fastero.com/blog/colab-compute-units)). Compute units expire after 90 days. Check `colab usage` before each job.

---

## 7. Source list

Google, primary:
- Colab FAQ: https://research.google.com/colaboratory/faq.html
- Colab ToS v6 (last modified 2026-08-13): https://research.google.com/colaboratory/tos_v6.html
- Google Developers Blog, Colab in Google AI plans (2026-09-22): https://developers.googleblog.com/colab-is-now-part-of-your-google-ai-plan
- Google Developers Blog, Colab CLI (2026-06-05): https://developers.googleblog.com/en/introducing-the-google-colab-cli
- Google One Help, AI Pro benefits (200 CCUs): https://support.google.com/googleone/answer/14534406?hl=en
- Google One benefit restrictions (no Colab on trials): https://support.google.com/googleone/answer/16105039
- Google One student offers: https://support.google.com/googleone/answer/17422238?hl=en
- Colab MCP reference: https://developers.google.com/colab/api/reference/mcp
- Local runtimes: https://research.google.com/colaboratory/local-runtimes.html

Official repos:
- google-colab-cli (README, docs/01 to 06, CHANGELOG, SKILL.md, issues #106, #160, #219, #320, #364): https://github.com/googlecolab/google-colab-cli
- colab-mcp: https://github.com/googlecolab/colab-mcp
- colab-vscode: https://github.com/googlecolab/colab-vscode
- colabtools #6081 (Python 3.13), #6087 (Ubuntu 24.04): https://github.com/googlecolab/colabtools/issues/6081, https://github.com/googlecolab/colabtools/issues/6087

Third party (secondary, treat with caution):
- Fastero: https://fastero.com/blog/colab-compute-units, https://fastero.com/blog/colab-vscode, https://fastero.com/blog/colab-disconnect
- xpy.me (real AI Pro account, 2026-12-13): https://xpy.me/en/posts/tech/google-colab-cli-ssh
- Sulat (agents + CLI + MCP, 2026-12-03): https://news.sulat.com/2026/12/03/colab-coding-agents
- ExplainX (claimed vs verified, 2026-10-10): https://www.explainx.ai/blog/google-ai-pro-colab-a100-h100-200-compute-units-claimed-vs-verified-2026
- note.com plan CU table (2026-11-17): https://note.com/fuukeitaro/n/n876862dfcb6d?hl=en
- PocketVina Colab OpenCL setup: https://github.com/BIMSBbioinfo/PocketVina/blob/main/notebooks/colab_setup.py
- SO, OpenCL T4 (2023): https://stackoverflow.com/questions/76336964/opencl-not-detecting-t4-hardware-accelerator-in-colab
- pyopencl install docs: https://documen.tician.de/pyopencl/misc.html
- colab-ssh: https://github.com/WassimBenzarti/colab-ssh
