# Hackathon 1.4: molecular structure from NC-AFM

Sim-to-real adaptation of Graph-AFM (SINGROUP) for experimental NC-AFM images, using PPAFM
simulations with real-scan artifact augmentation.

- `afm14/evalgraph.py` aligns a predicted atom set to a known structure and scores recall / precision.
- `afm14/realdata.py` loads real stacks and runs a model.
- `afm14/finetune.py` fine-tunes the pretrained model on freshly simulated, augmented AFM images.
- `afm14/refs/` reference structures for validation molecules.
- `patches/` local fixes to Graph-AFM (CPU peak finding, no nvcc needed).

## Colab (A100)
```python
!git clone https://github.com/EmilioVenegas/afm-structure-hackathon /content/afm-repo
# upload download.zip (the organisers' HRAFM data) to /content first
!bash /content/afm-repo/colab_setup.sh
%cd /content/hackaton/afm14
!python finetune.py --out runs/colab1 --steps 6000 --bs 32 --lr 2e-4 --eval_every 500
```
Resume from a checkpoint with `--init runs/ft1/stepNNN.pth`.
