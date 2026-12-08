"""Aux script: Temperature blocks generator.

Python port of temperature_blocks_generator.m.

Builds two block sequences (CB first / BG first) and saves them as space-delimited
CSV files with one row per block and two integer columns:
    column 1 -> CB temperature (TEC1)
    column 2 -> BG temperature (TEC2)
These files are the input read by TemperatureControl_2TECs_V2.bonsai (CsvReader, "%i %i").

Only the Python standard library is used.
"""

import os
import random

# %% General parameters
sess = 'TMBB7'
rootdir = r'E:\temperatureData\20260404_WatchesGroup\0_Calib'
savepath = os.path.join(rootdir, sess)
os.makedirs(savepath, exist_ok=True)

# %% Temperatures
temp_baseline = 36
temp_CB = [5, 15, 50]
temp_BG = [5, 15, 50]


def make_block(temps, baseline):
    """One block: shuffled stimulation temperatures, each followed by the baseline.

    Same as the MATLAB:
        blocks = nan(block_length,1);
        blocks(2:2:end) = temp_baseline;
        blocks(1:2:end) = temps(randperm(length(temps)));
    e.g. [50, 36, 5, 36, 15, 36]
    """
    shuffled = random.sample(temps, len(temps))  # = temps(randperm(length(temps)))
    block = []
    for t in shuffled:
        block += [t, baseline]
    return block


block_length = len(temp_CB) * 2
baseline_block = [temp_baseline] * block_length

blocks_CB1 = make_block(temp_CB, temp_baseline)
blocks_BG1 = make_block(temp_BG, temp_baseline)
blocks_CB2 = make_block(temp_CB, temp_baseline)
blocks_BG2 = make_block(temp_BG, temp_baseline)

# %% Create
# Each matrix is a list of rows [CB, BG]; the first row is the baseline.
col_CB = [temp_baseline] + blocks_CB1 + baseline_block + blocks_CB2 + baseline_block
col_BG = [temp_baseline] + baseline_block + blocks_BG1 + baseline_block + blocks_BG2
blocks_CB1st = [list(row) for row in zip(col_CB, col_BG)]

col_CB = [temp_baseline] + baseline_block + blocks_CB1 + baseline_block + blocks_CB2
col_BG = [temp_baseline] + blocks_BG1 + baseline_block + blocks_BG2 + baseline_block
blocks_BG1st = [list(row) for row in zip(col_CB, col_BG)]


def print_matrix(name, matrix):
    print(f'{name} =')
    for row in matrix:
        print('  ' + '  '.join(f'{v:3d}' for v in row))
    print()


print_matrix('blocks_CB1st', blocks_CB1st)
print_matrix('blocks_BG1st', blocks_BG1st)


# %% Save csv
def save_csv(path, matrix):
    """Equivalent of dlmwrite(path, matrix, 'precision', '%1.0f', 'Delimiter', ' ')."""
    with open(path, 'w', newline='\r\n') as f:
        for row in matrix:
            f.write(' '.join(f'{v:1.0f}' for v in row) + '\n')


filename = 'temperature_blocks'
save_csv(os.path.join(savepath, filename + '_CB1st.csv'), blocks_CB1st)
save_csv(os.path.join(savepath, filename + '_BG1st.csv'), blocks_BG1st)
