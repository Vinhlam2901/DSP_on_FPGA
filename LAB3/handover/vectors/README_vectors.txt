N=503 (LPF 4 kHz: 49 taps đệm 0) D=251 W_IN=24 W_BAND=26 W_OUT=24
Mỗi dòng một mẫu, hex bù 2. <case>_x.mem là đầu vào; L/H/bass/mid/treble rộng W_BAND bit;
y_<gain set> rộng 24 bit. Gain set g_A_B_C = gain bass/mid/treble (p = +, m = -) dB.
Lịch sử đường trễ ban đầu = 0 (RTL phải xóa RAM đường trễ trước mẫu đầu).

impulse                g_0_0_0         samples= 1024 at_rail=0
impulse                g_p12_0_m12     samples= 1024 at_rail=0
impulse                g_m12_p12_m12   samples= 1024 at_rail=0
impulse                g_m12_m12_p12   samples= 1024 at_rail=1
tones_100_1k_10k       g_0_0_0         samples= 4096 at_rail=0
tones_100_1k_10k       g_p12_0_m12     samples= 4096 at_rail=1229
tones_100_1k_10k       g_m12_p12_m12   samples= 4096 at_rail=1357
tones_100_1k_10k       g_m12_m12_p12   samples= 4096 at_rail=1394
tones_low_no_sat       g_0_0_0         samples= 4096 at_rail=0
tones_low_no_sat       g_p12_0_m12     samples= 4096 at_rail=0
tones_low_no_sat       g_m12_p12_m12   samples= 4096 at_rail=0
tones_low_no_sat       g_m12_m12_p12   samples= 4096 at_rail=0
chirp_20_20k           g_0_0_0         samples= 8192 at_rail=0
chirp_20_20k           g_p12_0_m12     samples= 8192 at_rail=2627
chirp_20_20k           g_m12_p12_m12   samples= 8192 at_rail=2830
chirp_20_20k           g_m12_m12_p12   samples= 8192 at_rail=1427
noise_fullscale        g_0_0_0         samples= 4096 at_rail=0
noise_fullscale        g_p12_0_m12     samples= 4096 at_rail=8
noise_fullscale        g_m12_p12_m12   samples= 4096 at_rail=936
noise_fullscale        g_m12_m12_p12   samples= 4096 at_rail=2678
square_1k_fullscale    g_0_0_0         samples= 4096 at_rail=1925
square_1k_fullscale    g_p12_0_m12     samples= 4096 at_rail=1618
square_1k_fullscale    g_m12_p12_m12   samples= 4096 at_rail=3528
square_1k_fullscale    g_m12_m12_p12   samples= 4096 at_rail=963
