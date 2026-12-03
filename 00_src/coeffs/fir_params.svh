`ifndef FIR_PARAMS_SVH
`define FIR_PARAMS_SVH
localparam int FIR_N_TAPS = 64;
localparam int FIR_W_IN   = 24;
localparam int FIR_W_COEF = 18;
localparam int FIR_F_COEF = 17;
localparam int FIR_W_ACC  = 42;
localparam int FIR_W_OUT  = 24;
localparam int FIR_SYMMETRIC = 1;

localparam logic [FIR_N_TAPS*FIR_W_COEF-1:0] FIR_COEF_FLAT =
  {18'h3FFB0, 18'h3FFC0, 18'h3FFBF, 18'h3FFD5, 18'h0000F, 18'h00071, 18'h000FA, 18'h001A1, 18'h00252, 18'h002F0, 18'h00358, 18'h00364, 18'h002F3, 18'h001F0, 18'h0005A, 18'h3FE47, 18'h3FBEA, 18'h3F98F, 18'h3F797, 18'h3F66D, 18'h3F67A, 18'h3F816, 18'h3FB7B, 18'h000B6, 18'h007A1, 18'h00FE2, 18'h018F1, 18'h02220, 18'h02AB0, 18'h031E6, 18'h0371B, 18'h039D7, 18'h039D7, 18'h0371B, 18'h031E6, 18'h02AB0, 18'h02220, 18'h018F1, 18'h00FE2, 18'h007A1, 18'h000B6, 18'h3FB7B, 18'h3F816, 18'h3F67A, 18'h3F66D, 18'h3F797, 18'h3F98F, 18'h3FBEA, 18'h3FE47, 18'h0005A, 18'h001F0, 18'h002F3, 18'h00364, 18'h00358, 18'h002F0, 18'h00252, 18'h001A1, 18'h000FA, 18'h00071, 18'h0000F, 18'h3FFD5, 18'h3FFBF, 18'h3FFC0, 18'h3FFB0};

function automatic logic signed [FIR_W_COEF-1:0] fir_coef(input int i);
  case (i)
      0: fir_coef = -18'sd80;
      1: fir_coef = -18'sd64;
      2: fir_coef = -18'sd65;
      3: fir_coef = -18'sd43;
      4: fir_coef = 18'sd15;
      5: fir_coef = 18'sd113;
      6: fir_coef = 18'sd250;
      7: fir_coef = 18'sd417;
      8: fir_coef = 18'sd594;
      9: fir_coef = 18'sd752;
      10: fir_coef = 18'sd856;
      11: fir_coef = 18'sd868;
      12: fir_coef = 18'sd755;
      13: fir_coef = 18'sd496;
      14: fir_coef = 18'sd90;
      15: fir_coef = -18'sd441;
      16: fir_coef = -18'sd1046;
      17: fir_coef = -18'sd1649;
      18: fir_coef = -18'sd2153;
      19: fir_coef = -18'sd2451;
      20: fir_coef = -18'sd2438;
      21: fir_coef = -18'sd2026;
      22: fir_coef = -18'sd1157;
      23: fir_coef = 18'sd182;
      24: fir_coef = 18'sd1953;
      25: fir_coef = 18'sd4066;
      26: fir_coef = 18'sd6385;
      27: fir_coef = 18'sd8736;
      28: fir_coef = 18'sd10928;
      29: fir_coef = 18'sd12774;
      30: fir_coef = 18'sd14107;
      31: fir_coef = 18'sd14807;
      32: fir_coef = 18'sd14807;
      33: fir_coef = 18'sd14107;
      34: fir_coef = 18'sd12774;
      35: fir_coef = 18'sd10928;
      36: fir_coef = 18'sd8736;
      37: fir_coef = 18'sd6385;
      38: fir_coef = 18'sd4066;
      39: fir_coef = 18'sd1953;
      40: fir_coef = 18'sd182;
      41: fir_coef = -18'sd1157;
      42: fir_coef = -18'sd2026;
      43: fir_coef = -18'sd2438;
      44: fir_coef = -18'sd2451;
      45: fir_coef = -18'sd2153;
      46: fir_coef = -18'sd1649;
      47: fir_coef = -18'sd1046;
      48: fir_coef = -18'sd441;
      49: fir_coef = 18'sd90;
      50: fir_coef = 18'sd496;
      51: fir_coef = 18'sd755;
      52: fir_coef = 18'sd868;
      53: fir_coef = 18'sd856;
      54: fir_coef = 18'sd752;
      55: fir_coef = 18'sd594;
      56: fir_coef = 18'sd417;
      57: fir_coef = 18'sd250;
      58: fir_coef = 18'sd113;
      59: fir_coef = 18'sd15;
      60: fir_coef = -18'sd43;
      61: fir_coef = -18'sd65;
      62: fir_coef = -18'sd64;
      63: fir_coef = -18'sd80;
    default: fir_coef = '0;
  endcase
endfunction
`endif
