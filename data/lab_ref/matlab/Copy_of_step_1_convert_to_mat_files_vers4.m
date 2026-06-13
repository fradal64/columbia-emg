clc; clear;
fileName = inputdlg('Enter .mat Filename', 'name it', 1,...
                    {'CP0_t__H.mat'});
[fvhdr, pvhdr] = uigetfile('*.vhdr', 'Select VHDR file');
[fcoord, pcoord] = uigetfile('*.txt', 'Select Coordinate File');
[fgrid, pgrid] = uigetfile('*.txt', 'Select Grid File');

eeglab
[EEG, com] = pop_loadbv(pvhdr, fvhdr);
close all;
clear ALLCOM ALLEEG CURRENTSET CURRENTSTUDY LASTCOM STUDY com

loc(1).location = 'R_fdi'; %(left hemisphere)
loc(2).location = 'R_wri';
loc(3).location = 'R_bic';
loc(4).location = 'L_fdi'; % (right hemisphere)
loc(5).location = 'L_wri';
loc(6).location = 'L_bic';

for n1 = 1:6
    loc(n1).emgData = squeeze(EEG.data(n1,:,:))';
    loc(n1).emg.sr = EEG.srate;
    loc(n1).emg.time = EEG.times;
    loc(n1).emg.urevent = EEG.urevent;
    loc(n1).emg.event = EEG.event;
    loc(n1).emg.comments = EEG.comments;
end

fid = fopen([pcoord,fcoord], 'r');
for n1 = 1:6
    tline = fgets(fid);
end
firstCol = textscan(fid, '%s %*[^\n]','delimiter','\t');
samp = find(strcmp('# Sample Name', firstCol{1,1})==1);
no_targets = samp-1;
ALM = find(strcmp('# Anatomical Landmark Name',firstCol{1,1})==1);
no_samples = ALM-samp-1;
fid = fopen([pcoord,fcoord], 'r');
for n1 = 1:6
    tline = fgets(fid);
end
% str = textscan(fid,'%s','delimiter','\t','whitespace','\t')
format = '%s %f %f %f %f %f %f %f %f %f %f %f %f';
targets = textscan(fid, format,'delimiter', '\t');
targets{1}(size(targets{1},1)) = [];
tline = fgets(fid);
 format = '%s %f %s %f %f %f %f %f %f %f %f %f %f %f %f %s %s %s %s %s %s %s %s %s %s %s %s %s %s %s %s';
%format = '%s %f %s %f %f %f %f %f %f %f %f %f %f %f %f %f %f %f %s %s %s %s %s %s %s %s %s %s %s %s %s %s %s %s %s';
samples = textscan(fid, format,'delimiter', '\t');
samples{1}(size(samples{1},1)) = [];
tline = fgets(fid);
format = '%s %s %f %f %f';
landmarks = textscan(fid, format,'delimiter', '\t');
clear ALM EEG fid firstCol format n1 pcoord pvhdr samp tline

% now selecting rect. grid file.
fid = fopen([pgrid,fgrid], 'r');
for n1 = 1:6
    tline = fgets(fid);
end
% str = textscan(fid,'%s','delimiter','\t','whitespace','\t')
format = '%s %f %f %f %f %f %f %f %f %f %f %f %f';
gridPoints = textscan(fid, format,'delimiter', '\t');
clear format fid tline n1
save(fileName{1})
% [name a b c d e f g h i j k l] = textread(fid,'%s %d %d %d %d %d %d %d %d %d %d %d %d,'delimiter','\t')
% textscan, textread, strread, fscanf, dlmread
% targets: string then 12 numbers.
%