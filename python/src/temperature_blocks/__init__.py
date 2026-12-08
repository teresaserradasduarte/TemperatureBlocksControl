"""Generate the temperature block CSV for one session, straight into its output folder.

Reads config/config.yml, creates <output_root>/<batch>/<animal_id>/<session>/ and writes there:
    temperature_blocks_<animal>_<session>_<time>.csv   rows of "CB BG seconds" (TEC1 temperature,
                                                       TEC2 temperature, row duration), read by Bonsai
    config_used_<time>.yml                             the config, the seed used, when it ran, and
                                                       which CSV it belongs to
<animal> = animal_id without its leading number. <time> = HHmmss (as in Pull2Reach), so running
again never overwrites anything: it adds a new pair.
It also writes the CSV's full path to config/next_session.txt, which Bonsai reads at start.

Run from the python/ folder:
    uv run generate-blocks
    uv run generate-blocks --config path/to/other_config.yml
"""

import argparse
import random
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = REPO_ROOT / "config" / "config.yml"
# Read by the Bonsai workflow at start (../config/next_session.txt from src/), then emptied by it,
# so each generated CSV is used for one Bonsai run only.
NEXT_SESSION = REPO_ROOT / "config" / "next_session.txt"
REGIONS = ("CB", "BG")
MODES = ("both", "CB_only", "BG_only", "baseline")
SEED_OPTIONS = ("daily", "new", "existing")
# Settings that decide the CSV content; compared when temperature_seed is "existing".
CONTENT_KEYS = ("mode", "first_region", "n_blocks", "baseline_temperature", "temps_CB", "temps_BG",
                "first_baseline_duration", "block_duration")
TIME_SUFFIX = "%H%M%S"  # HHmmss, e.g. 171530, like Pull2Reach


class ConfigError(Exception):
    pass


def is_whole_number(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def duration_seconds(value, name: str) -> int:
    """'HH:MM:SS' (e.g. 00:03:00) or a whole number of seconds (e.g. 180) -> seconds.
    Note: YAML itself already turns an unquoted 1:30:00 (no leading zero) into 5400 seconds."""
    if is_whole_number(value):
        seconds = value
    else:
        m = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)", str(value).strip())
        if not m:
            raise ConfigError(f"{name} must be HH:MM:SS (e.g. 00:03:00) or whole seconds, got {value!r}")
        seconds = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
    if seconds <= 0:
        raise ConfigError(f"{name} must be longer than 0 seconds, got {value!r}")
    return seconds


def hms(seconds: int) -> str:
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


# ---------------------------------------------------------------------------- config
def load_config(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    def get(d, key, where):
        if not isinstance(d, dict) or key not in d:
            raise ConfigError(f"missing '{key}' in {where}")
        return d[key]

    for key in ("animal_id", "batch", "output_root"):
        if not str(get(cfg, key, "config")).strip():
            raise ConfigError(f"'{key}' is empty")
    if not str(get(get(cfg, "session", "config"), "name", "session")).strip():
        raise ConfigError("'session.name' is empty")

    tc = get(cfg, "temperature_control", "config")
    mode = get(tc, "mode", "temperature_control")
    if mode not in MODES:
        raise ConfigError(f"mode must be one of {MODES}, got {mode!r}")
    if mode in ("both", "baseline") and get(tc, "first_region", "temperature_control") not in REGIONS:
        raise ConfigError(f"first_region must be one of {REGIONS}, got {tc['first_region']!r}")

    n_blocks = get(tc, "n_blocks", "temperature_control")
    if not is_whole_number(n_blocks) or n_blocks < 1:
        raise ConfigError(f"n_blocks must be a whole number >= 1, got {n_blocks!r}")

    # Bonsai reads the CSV with ScanPattern "%i %i", so every temperature must be a whole number.
    def check_int(value, name):
        if not is_whole_number(value):
            raise ConfigError(f"{name} must be a whole number (Bonsai reads %i), got {value!r}")

    check_int(get(tc, "baseline_temperature", "temperature_control"), "baseline_temperature")
    for region in REGIONS:
        temps = get(tc, f"temps_{region}", "temperature_control")
        if not isinstance(temps, list) or not temps:
            raise ConfigError(f"temps_{region} must be a non-empty list")
        for t in temps:
            check_int(t, f"temps_{region} value")

    for key in ("first_baseline_duration", "block_duration"):
        duration_seconds(get(tc, key, "temperature_control"), key)

    seed = get(tc, "temperature_seed", "temperature_control")
    if not (seed in SEED_OPTIONS or is_whole_number(seed)):
        raise ConfigError(f"temperature_seed must be one of {SEED_OPTIONS} or a whole number, got {seed!r}")
    return cfg


# ---------------------------------------------------------------------------- blocks
def block_regions(tc: dict) -> list[str]:
    """Which region is manipulated in each block, e.g. ['CB', 'BG', 'CB', 'BG']."""
    if tc["mode"] == "CB_only":
        return ["CB"] * tc["n_blocks"]
    if tc["mode"] == "BG_only":
        return ["BG"] * tc["n_blocks"]
    # both, and baseline (which keeps the same layout and length as both)
    first = tc["first_region"]
    other = "BG" if first == "CB" else "CB"
    return [first if i % 2 == 0 else other for i in range(tc["n_blocks"])]


def make_block(temps: list[int], baseline: int, rng: random.Random) -> list[int]:
    """Shuffled temperatures, each followed by the baseline, e.g. [50, 36, 5, 36, 15, 36]."""
    block = []
    for t in rng.sample(temps, len(temps)):
        block += [t, baseline]
    return block


def build_rows(tc: dict, rng: random.Random) -> list[tuple[int, int, int]]:
    """Rows of (CB, BG, duration in seconds). First row is baseline on both and lasts
    first_baseline_duration; every other row lasts block_duration. In each block one region is
    manipulated and the other stays at baseline, as in the original MATLAB script.
    In baseline mode every row is baseline on both, with the same number of rows as mode both."""
    baseline = tc["baseline_temperature"]
    first = duration_seconds(tc["first_baseline_duration"], "first_baseline_duration")
    block = duration_seconds(tc["block_duration"], "block_duration")
    rows = [(baseline, baseline, first)]
    for region in block_regions(tc):
        for t in make_block(tc[f"temps_{region}"], baseline, rng):
            if tc["mode"] == "baseline":
                rows.append((baseline, baseline, block))
            elif region == "CB":
                rows.append((t, baseline, block))
            else:
                rows.append((baseline, t, block))
    return rows


# ---------------------------------------------------------------------------- seed / existing
def daily_seed(today: date) -> int:
    """The date as a number, e.g. 8 Dec 2026 -> 20261208."""
    return int(today.strftime("%Y%m%d"))


def as_datetime(value):
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def last_generated(batch_folder: Path):
    """The block CSV generated last in this batch (any animal, any session), found through the
    generated_at time and blocks_file name stored in each config_used_<time>.yml.
    Returns (csv path, its config_used) or None."""
    latest = None
    for used_path in batch_folder.glob("*/*/config_used_*.yml"):
        try:
            with open(used_path, encoding="utf-8") as f:
                used = yaml.safe_load(f)
            when = as_datetime(used.get("generated_at"))
            csv_path = used_path.parent / str(used.get("blocks_file"))
        except (OSError, yaml.YAMLError, AttributeError):
            continue
        if when is None or not csv_path.is_file():
            continue
        if latest is None or when > latest[0]:
            latest = (when, csv_path, used)
    return None if latest is None else latest[1:]


def settings_differences(current: dict, previous: dict) -> list[str]:
    diffs = []
    for key in CONTENT_KEYS:
        if current.get(key) != previous.get(key):
            diffs.append(f"  {key}: this config = {current.get(key)!r}, copied session = {previous.get(key)!r}")
    return diffs


# ---------------------------------------------------------------------------- output
def animal_name(animal_id) -> str:
    """animal_id without its leading number, for file names: '6_Tissot' -> 'Tissot'.
    An id without a leading number is kept as it is."""
    return re.sub(r"^\d+_", "", str(animal_id))


def session_folder(cfg: dict, config_path: Path) -> Path:
    return (batch_folder(cfg, config_path) / str(cfg["animal_id"]) / str(cfg["session"]["name"])).resolve()


def batch_folder(cfg: dict, config_path: Path) -> Path:
    root = Path(cfg["output_root"])
    if not root.is_absolute():
        root = config_path.parent / root
    return (root / str(cfg["batch"])).resolve()


def write_csv(path: Path, rows: list[tuple[int, int, int]]) -> None:
    # Space separated, CRLF line endings (as the MATLAB dlmwrite output). Bonsai reads "%i %i %i".
    with open(path, "w", newline="\r\n") as f:
        for cb, bg, seconds in rows:
            f.write(f"{cb} {bg} {seconds}\n")


def read_csv(path: Path) -> list[tuple[int, int, int]]:
    with open(path, encoding="utf-8") as f:
        rows = [tuple(int(v) for v in line.split()) for line in f if line.strip()]
    if any(len(r) != 3 for r in rows):
        raise ValueError(f"{path.name} does not have 3 columns (CB BG seconds); it was made before "
                         f"durations were added, so it cannot be reused.")
    return rows


def print_rows(rows: list[tuple[int, int, int]]) -> None:
    print("  row   CB   BG   duration")
    for i, (cb, bg, seconds) in enumerate(rows):
        print(f"  {i:3d}  {cb:3d}  {bg:3d}   {hms(seconds)}")
    print(f"  total session: {hms(sum(r[2] for r in rows))}")


def main(argv=None, now: datetime | None = None) -> int:
    """`now` is only for testing (e.g. a session just after midnight); normally the current time."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG,
                        help=f"config file (default: {DEFAULT_CONFIG})")
    args = parser.parse_args(argv)
    config_path = args.config.resolve()
    now = now or datetime.now()

    try:
        cfg = load_config(config_path)
    except (OSError, yaml.YAMLError, ConfigError) as e:
        print(f"Config error ({config_path}): {e}", file=sys.stderr)
        return 1

    tc = cfg["temperature_control"]
    option = tc["temperature_seed"]
    folder = session_folder(cfg, config_path)
    suffix = now.strftime(TIME_SUFFIX)
    csv_path = folder / f"temperature_blocks_{animal_name(cfg['animal_id'])}_{cfg['session']['name']}_{suffix}.csv"
    used_path = folder / f"config_used_{suffix}.yml"

    # The time suffix makes names unique; this only triggers if run twice within the same second.
    for path in (csv_path, used_path):
        if path.exists():
            print(f"Not overwriting {path}. Wait a second and run again.", file=sys.stderr)
            return 1

    copied_from = None
    if option == "existing":
        found = last_generated(batch_folder(cfg, config_path))
        if found is None:
            print(f"temperature_seed is 'existing', but no earlier block CSV was found in\n"
                  f"  {batch_folder(cfg, config_path)}\nUse daily, new or a number instead.", file=sys.stderr)
            return 1
        source_csv, source_used = found
        try:
            rows = read_csv(source_csv)
        except ValueError as e:
            print(f"temperature_seed is 'existing', but {e}\nUse daily, new or a number instead.",
                  file=sys.stderr)
            return 1
        source_tc = source_used.get("temperature_control", {})
        seed = source_tc.get("seed_used")
        copied_from = source_csv.relative_to(batch_folder(cfg, config_path)).as_posix()
        diffs = settings_differences(tc, source_tc)
        if diffs:
            print("WARNING: the copied session used different settings than this config.\n"
                  "The copied CSV is used as it is; the settings below in this config are ignored:\n"
                  + "\n".join(diffs) + "\n", file=sys.stderr)
    else:
        if option == "daily":
            seed = daily_seed(now.date())
        elif option == "new":
            seed = random.SystemRandom().randrange(2**31)
        else:
            seed = option
        rows = build_rows(tc, random.Random(seed))

    folder.mkdir(parents=True, exist_ok=True)
    if copied_from:
        shutil.copyfile(source_csv, csv_path)  # exact copy of the earlier file
    else:
        write_csv(csv_path, rows)

    used_tc = {**tc, "seed_used": seed}
    if copied_from:
        # Record the settings that actually produced the copied CSV, not the ignored ones.
        used_tc.update({k: source_tc[k] for k in CONTENT_KEYS if k in source_tc})
        used_tc["copied_from"] = copied_from
    used = {**cfg, "temperature_control": used_tc,
            "generated_at": now.isoformat(timespec="seconds"), "blocks_file": csv_path.name}
    with open(used_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(used, f, sort_keys=False)

    # Tell Bonsai which CSV to use next (full path, one line). Replaces whatever was there.
    NEXT_SESSION.write_text(str(csv_path), encoding="utf-8")

    print(f"Config:  {config_path}")
    if copied_from:
        print(f"Mode:    copied from {copied_from}  | seed: {seed}")
    else:
        print(f"Mode:    {tc['mode']}  | blocks: {' '.join(block_regions(tc))}  "
              f"| temperature_seed: {option} -> seed {seed}")
    print_rows(rows)
    print(f"\n{len(rows)} rows written to:\n  {csv_path}\n  {used_path}")
    print(f"\nBonsai will use this CSV on its next start (path saved in {NEXT_SESSION}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
