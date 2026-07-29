%% Aux script: Temperatue blocks generator
clear; close all; clc

%% General parameters
sess = 'TMBB7';
rootdir = 'E:\temperatureData\20260404_WatchesGroup\0_Calib';
savepath = fullfile(rootdir,sess);
if ~exist(savepath,'dir'), mkdir(savepath); end

%% Temperatures
temp_baseline = 36;
temp_CB = [5, 15, 50];
temp_BG = [5, 15, 50];

%% random_indices = randi(length(temp_CB), 1, num_samples);

block_length = length(temp_CB)*2;
baseline_block = repmat(temp_baseline,[block_length 1]);

blocks_CB1 = nan(block_length,1);
blocks_CB1(2:2:end) = temp_baseline;
blocks_CB1(1:2:end)= temp_CB(randperm(length(temp_CB)));
blocks_CB1(1:2:end)= temp_CB(randperm(length(temp_CB)));

blocks_BG1 = nan(block_length,1);
blocks_BG1(2:2:end) = temp_baseline;
blocks_BG1(1:2:end)= temp_BG(randperm(length(temp_BG)));
blocks_BG1(1:2:end)= temp_BG(randperm(length(temp_BG)));

blocks_CB2 = nan(block_length,1);
blocks_CB2(2:2:end) = temp_baseline;
blocks_CB2(1:2:end)= temp_CB(randperm(length(temp_CB)));
blocks_CB2(1:2:end)= temp_CB(randperm(length(temp_CB)));

blocks_BG2 = nan(block_length,1);
blocks_BG2(2:2:end) = temp_baseline;
blocks_BG2(1:2:end)= temp_BG(randperm(length(temp_BG)));
blocks_BG2(1:2:end)= temp_BG(randperm(length(temp_BG)));


% Create
blocks_CB1st = cat(2,...
    [temp_baseline;blocks_CB1;baseline_block;blocks_CB2;baseline_block],...
    [temp_baseline;baseline_block;blocks_BG1;baseline_block;blocks_BG2]);

blocks_BG1st = cat(2,...
    [temp_baseline;baseline_block;blocks_CB1;baseline_block;blocks_CB2],...
    [temp_baseline;blocks_BG1;baseline_block;blocks_BG2;baseline_block]);

blocks_CB1st
blocks_BG1st

%% Save csv
filename = 'temperature_blocks';
dlmwrite(strcat(savepath,filesep,filename,'_CB1st.csv'),blocks_CB1st,'precision','%1.0f','Delimiter',' ')
dlmwrite(strcat(savepath,filesep,filename,'_BG1st.csv'),blocks_BG1st,'precision','%1.0f','Delimiter',' ')
