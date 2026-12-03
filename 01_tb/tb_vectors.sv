module tb_vectors;
  localparam int GAP  = 80;
  localparam int NMAX = 65536;

  logic clk = 0, rst_n = 0, in_valid = 0;
  logic signed [23:0] x = '0;
  wire  [3:0] ready, ov;
  wire  signed [23:0] y [0:3];
  always #5 clk = ~clk;

  genvar g;
  generate
    for (g = 0; g < 4; g = g + 1) begin : core
      filter_example #(.USE_IIR(g[1]), .FOLDED(g[0])) u (
        .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_ready(ready[g]),
        .x(x), .out_valid(ov[g]), .y(y[g]));
    end
  endgenerate

  logic [23:0] mem [0:NMAX-1];
  string name, vec_dir, out_dir, fname;
  integer n, fd [0:3], k, i, cnt [0:3];

  always @(posedge clk) begin
    for (int c = 0; c < 4; c++)
      if (rst_n && ov[c]) begin
        $fwrite(fd[c], "%06h\n", y[c] & 24'hFFFFFF);
        cnt[c] = cnt[c] + 1;
      end
  end

  initial begin
    if (!$value$plusargs("name=%s", name)) $fatal(1, "thiếu +name");
    if (!$value$plusargs("n=%d", n)) $fatal(1, "thiếu +n");
    if (!$value$plusargs("vec=%s", vec_dir)) vec_dir = "../01_tb/vectors";
    if (!$value$plusargs("out=%s", out_dir)) out_dir = "../01_tb/out";
    $readmemh({vec_dir, "/", name, "_in.mem"}, mem, 0, n - 1);
    for (k = 0; k < 4; k++) begin
      case (k)
        0: fname = {out_dir, "/", name, "_fir_baseline_out.mem"};
        1: fname = {out_dir, "/", name, "_fir_folded_out.mem"};
        2: fname = {out_dir, "/", name, "_iir_baseline_out.mem"};
        default: fname = {out_dir, "/", name, "_iir_folded_out.mem"};
      endcase
      fd[k] = $fopen(fname, "w");
      cnt[k] = 0;
    end
    repeat (4) @(posedge clk);
    rst_n = 1;
    repeat (4) @(posedge clk);
    for (i = 0; i < n; i++) begin
      @(negedge clk);
      while (ready != 4'hF) @(negedge clk);
      x = mem[i];
      in_valid = 1;
      @(negedge clk);
      in_valid = 0;
      repeat (GAP - 1) @(negedge clk);
    end
    repeat (GAP) @(posedge clk);
    for (k = 0; k < 4; k++) $fclose(fd[k]);
    $display("%s: %0d mẫu vào, ra %0d/%0d/%0d/%0d", name, n, cnt[0], cnt[1], cnt[2], cnt[3]);
    $finish;
  end
endmodule
