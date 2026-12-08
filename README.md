# TemperatureBlocksControl

This is a repository containing the Bonsai workflow developed for changing the temperature of two TEC devices in blocks.

## Before each session

1. Edit `config/config.yml` (animal, session, mode, temperatures, seed) and save it.
2. Run `RUN_BEFORE_EACH_SESSION.py` (in VS Code: open it and click Run). It saves the temperature blocks
   in `output/<batch>/<animal_id>/<session>/`.
3. Open `src/TemperatureControl_2TECs_V2.bonsai` in Bonsai and press play.

New computer: run `Setup.cmd` once first (installs uv, Bonsai and the Python environment).
