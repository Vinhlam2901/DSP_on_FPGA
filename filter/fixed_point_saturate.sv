// Round a signed fixed-point value, then clamp it to the output width.
module fixed_point_saturate #(
  parameter integer W_IN = 48,
  parameter integer W_OUT = 24,
  parameter integer SHIFT = 0,
  parameter bit ROUND_TOWARD_ZERO = 1'b0,
  parameter integer W_CALC = W_IN + 1 // Extra bit for the rounding addition.
)(
  input  logic signed [W_IN-1:0] value,
  output logic signed [W_OUT-1:0] result
);
  localparam logic signed [W_CALC-1:0] ONE = 1;
  localparam logic signed [W_CALC-1:0] ROUND_BIAS =
      (SHIFT == 0) ? '0 :
      ROUND_TOWARD_ZERO ? (ONE <<< SHIFT) - ONE : (ONE <<< (SHIFT - 1));
  localparam logic signed [W_CALC-1:0] MAX_OUT = (ONE <<< (W_OUT - 1)) - ONE;
  localparam logic signed [W_CALC-1:0] MIN_OUT = -(ONE <<< (W_OUT - 1));

  logic signed [W_CALC-1:0] scaled;
  always_comb begin
    scaled = W_CALC'(value);
    // A right shift floors negative values. The bias moves them toward zero
    // in truncation mode. In nearest mode, ties round toward positive infinity.
    if (!ROUND_TOWARD_ZERO || scaled < 0)
      scaled = scaled + ROUND_BIAS;
    scaled = scaled >>> SHIFT;

    if      (scaled > MAX_OUT) result = W_OUT'(MAX_OUT);
    else if (scaled < MIN_OUT) result = W_OUT'(MIN_OUT);
    else                       result = W_OUT'(scaled);
  end
endmodule
