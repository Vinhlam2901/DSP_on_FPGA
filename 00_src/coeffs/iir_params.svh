`ifndef IIR_PARAMS_SVH
`define IIR_PARAMS_SVH
localparam int IIR_N_SECTIONS = 3;
localparam int IIR_W_IN    = 24;
localparam int IIR_W_COEF  = 18;
localparam int IIR_F_COEF  = 16;
localparam int IIR_GUARD   = 3;
localparam int IIR_W_STATE = 27;
localparam int IIR_W_ACC   = 45;
localparam int IIR_W_OUT   = 24;

localparam logic [IIR_N_SECTIONS*5*IIR_W_COEF-1:0] IIR_COEF_FLAT =
  {18'h0F343, 18'h21E71, 18'h0405F, 18'h390F6, 18'h0405F, 18'h0DAF2, 18'h22DCB, 18'h00E6F, 18'h3EBDF, 18'h00E6F, 18'h00000, 18'h319FA, 18'h00000, 18'h00CEC, 18'h00CEC};

function automatic logic signed [IIR_W_COEF-1:0] iir_coef(input int k, input int j);
  case (k * 5 + j)
      0: iir_coef = 18'sd3308;
      1: iir_coef = 18'sd3308;
      2: iir_coef = 18'sd0;
      3: iir_coef = -18'sd58886;
      4: iir_coef = 18'sd0;
      5: iir_coef = 18'sd3695;
      6: iir_coef = -18'sd5153;
      7: iir_coef = 18'sd3695;
      8: iir_coef = -18'sd119349;
      9: iir_coef = 18'sd56050;
      10: iir_coef = 18'sd16479;
      11: iir_coef = -18'sd28426;
      12: iir_coef = 18'sd16479;
      13: iir_coef = -18'sd123279;
      14: iir_coef = 18'sd62275;
    default: iir_coef = '0;
  endcase
endfunction
`endif
