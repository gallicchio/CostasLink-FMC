# The project's own 3D models

| file | what it is | made by |
|---|---|---|
| `SMA_EndLaunch_Amphenol_132322.wrl`, `.step` | the antenna jacks J1300, J1350: Amphenol RF 132322, an end-launch SMA jack for a 1.57 mm board | `tools/sma_models.py`, from KiCad's `SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount.step` |
| `SMA_BWSMA-KWE-Z001.wrl`, `.step` | REF IN J650 and 1PPS IN J680: Bat Wireless BWSMA-KWE-Z001, a right-angle through-hole SMA jack | `tools/sma_models.py`, from KiCad's `SMA_Molex_73251-2200_Horizontal.step` |
| the other `.wrl` files | plain bodies of the part's size, for parts with no model in KiCad's library | `tools/models3d.py` |

The two jacks are KiCad's library models changed to the makers' drawings. For each, the library model's threaded barrel is kept, cut to length and scaled to the right diameter, and the body, legs and pin are drawn again. Each drawing's numbers are in `tools/sma_models.py`. The footprints name the `.wrl` files, which carry the colours. KiCad's STEP export uses the `.step` of the same name.

**Licence.** The two jacks' models are derived from the KiCad libraries' 3D models (https://gitlab.com/kicad/libraries/kicad-packages3D), which are licensed CC-BY-SA 4.0 with the KiCad libraries' exception. These derived files are under the same licence. The plain bodies are this project's own work, under the repository's licence.
