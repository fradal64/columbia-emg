fileName = inputdlg('Enter .mat Filename', 'name it', 1,...
                    {'CP0_t__H.mat'});
[fvhdr, pvhdr] = uigetfile('*.vhdr', 'Select VHDR file','/Lab/Human Experiments/CP-TMS study/Raw Data');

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

save(fileName{1})
% [name a b c d e f g h i j k l] = textread(fid,'%s %d %d %d %d %d %d %d %d %d %d %d %d,'delimiter','\t')
% textscan, textread, strread, fscanf, dlmread
% targets: string then 12 numbers.
%