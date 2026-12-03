`timescale 1ns/1ps

module tb_lab3_eq;
  localparam int MAX_SAMPLES = 8192;
  localparam int LATENCY = 254;
  string vector_dir;

  logic clk = 0;
  logic rst_n = 0;
  logic in_valid = 0;
  logic [23:0] sample_in = 0;
  logic [4:0] gain_bass = 12, gain_mid = 12, gain_treble = 12;
  wire ready, out_valid;
  wire [23:0] sample_out;
  wire [25:0] bass, mid, treble;

  logic [23:0] x_ref [0:MAX_SAMPLES-1];
  logic [23:0] y_ref [0:MAX_SAMPLES-1];
  logic [25:0] bass_ref [0:MAX_SAMPLES-1];
  logic [25:0] mid_ref [0:MAX_SAMPLES-1];
  logic [25:0] treble_ref [0:MAX_SAMPLES-1];
  logic [17:0] gain_ref [0:24];
  int cycle, due_cycle, accepted, received;
  int positive_clips, negative_clips;
  int total_samples = 0;
  int total_runs = 0;
  logic [101:0] last_output;
  string run_name;

  m_lab3_eq dut (
    .i_clk_core(clk), .i_rst_n_core(rst_n),
    .i_valid(in_valid), .i_sample(sample_in), .o_ready(ready),
    .i_gain_bass(gain_bass), .i_gain_mid(gain_mid), .i_gain_treble(gain_treble),
    .o_valid(out_valid), .o_sample(sample_out), .o_bass(bass), .o_mid(mid), .o_treble(treble)
  );

  // 12.288 MHz, with the half-period rounded to the bench precision.
  always #40.690 clk = ~clk;

  // Check timing before and after each register edge. Handle output and acceptance on the
  // same edge in that order so the pending transaction always belongs to the right sample.
  always @(posedge clk) begin : monitor
    bit accept_now;
    bit output_due;
    if (!rst_n) begin
      cycle = 0;
      due_cycle = -1;
      accepted = 0;
      received = 0;
      positive_clips = 0;
      negative_clips = 0;
      last_output = '0;
      #1;
      if ({ready, out_valid, sample_out, bass, mid, treble} !== '0)
        $fatal(1, "reset failed to clear outputs");
    end else begin
      cycle++;
      output_due = (cycle == due_cycle);
      if (ready !== ((due_cycle == -1) || output_due))
        $fatal(1, "%s: ready mismatch at cycle %0d", run_name, cycle);
      accept_now = in_valid && ready;
      #1;
      if (out_valid !== output_due)
        $fatal(1, "%s: valid mismatch at cycle %0d", run_name, cycle);
      if (output_due) begin
        if (bass !== bass_ref[received] || mid !== mid_ref[received] ||
            treble !== treble_ref[received] || sample_out !== y_ref[received]) begin
          $fatal(1, "%s n=%0d got y/bass/mid/treble %h %h %h %h expected %h %h %h %h",
                 run_name, received, sample_out, bass, mid, treble,
                 y_ref[received], bass_ref[received], mid_ref[received], treble_ref[received]);
        end
        if (sample_out === 24'h7fffff) positive_clips++;
        if (sample_out === 24'h800000) negative_clips++;
        last_output = {sample_out, bass, mid, treble};
        received++;
        due_cycle = -1;
      end else if ({sample_out, bass, mid, treble} !== last_output) begin
        $fatal(1, "%s: output data changed outside valid at cycle %0d", run_name, cycle);
      end
      if (accept_now) begin
        accepted++;
        due_cycle = cycle + LATENCY;
      end
    end
  end

  task automatic reset_dut();
    @(negedge clk);
    in_valid = 0;
    rst_n = 0;
    repeat (2) @(negedge clk);
    rst_n = 1;
  endtask

  function automatic int gain_index(input int n, input int offset);
    return (n + offset) % 32;
  endfunction

  function automatic longint signed gain_value(input int idx);
    return (idx < 25) ? longint'(gain_ref[idx]) : 16384;
  endfunction

  // Dynamic reference uses golden bands, its own gain ROM and signed arithmetic.
  function automatic logic [23:0] mixed_sample(input int n);
    longint signed sum;
    sum = $signed(bass_ref[n]) * gain_value(gain_index(n, 0));
    sum += $signed(mid_ref[n]) * gain_value(gain_index(n, 11));
    sum += $signed(treble_ref[n]) * gain_value(gain_index(n, 23));
    sum = (sum + 8192) >>> 14;
    if (sum > 8388607) return 24'h7fffff;
    if (sum < -8388608) return 24'h800000;
    return sum[23:0];
  endfunction

  task automatic load_bands(input string signal_name, input int count);
    $readmemh({vector_dir, "/", signal_name, "_x.mem"}, x_ref, 0, count-1);
    $readmemh({vector_dir, "/", signal_name, "_bass.mem"}, bass_ref, 0, count-1);
    $readmemh({vector_dir, "/", signal_name, "_mid.mem"}, mid_ref, 0, count-1);
    $readmemh({vector_dir, "/", signal_name, "_treble.mem"}, treble_ref, 0, count-1);
  endtask

  task automatic drive_stream(input int count, input int period, input bit dynamic_gain,
                              input int gb, input int gm, input int gt);
    int expected_pos, expected_neg;
    expected_pos = 0;
    expected_neg = 0;
    reset_dut();
    for (int n = 0; n < count; n++) begin
      @(negedge clk);
      if (!ready) $fatal(1, "%s: cannot accept sample %0d", run_name, n);
      in_valid = 1;
      sample_in = x_ref[n];
      gain_bass = 5'(dynamic_gain ? gain_index(n, 0) : gb);
      gain_mid = 5'(dynamic_gain ? gain_index(n, 11) : gm);
      gain_treble = 5'(dynamic_gain ? gain_index(n, 23) : gt);
      if (y_ref[n] === 24'h7fffff) expected_pos++;
      if (y_ref[n] === 24'h800000) expected_neg++;
      @(negedge clk);
      in_valid = 0;
      // Change the input immediately after acceptance to check sample/gain capture.
      sample_in = ~sample_in;
      gain_bass = ~gain_bass;
      gain_mid = ~gain_mid;
      gain_treble = ~gain_treble;
      repeat (period-2) @(negedge clk);
    end
    repeat (4) @(negedge clk);
    if (accepted != count || received != count || positive_clips != expected_pos ||
        negative_clips != expected_neg)
      $fatal(1, "%s: stream accounting or saturation counts differ", run_name);
    total_runs++;
    total_samples += count;
    $display("PASS %s samples=%0d period=%0d rails(+/-)=%0d/%0d",
             run_name, count, period, positive_clips, negative_clips);
  endtask

  task automatic run_signal(input string signal_name, input int count);
    load_bands(signal_name, count);
    run_name = {signal_name, " g_0_0_0"};
    $readmemh({vector_dir, "/", signal_name, "_y_g_0_0_0.mem"}, y_ref, 0, count-1);
    for (int n = 0; n < count; n++) begin
      if (y_ref[n] !== ((n < 251) ? 24'd0 : x_ref[n-251]))
        $fatal(1, "%s: unity golden differs from delayed input at sample %0d", run_name, n);
    end
    drive_stream(count, 256, 0, 12, 12, 12);
    if ($test$plusargs("trace") && signal_name == "impulse") $dumpoff;

    run_name = {signal_name, " g_p12_0_m12"};
    $readmemh({vector_dir, "/", signal_name, "_y_g_p12_0_m12.mem"}, y_ref, 0, count-1);
    drive_stream(count, 256, 0, 24, 12, 0);

    run_name = {signal_name, " g_m12_p12_m12"};
    $readmemh({vector_dir, "/", signal_name, "_y_g_m12_p12_m12.mem"}, y_ref, 0, count-1);
    drive_stream(count, 256, 0, 0, 24, 0);

    run_name = {signal_name, " g_m12_m12_p12"};
    $readmemh({vector_dir, "/", signal_name, "_y_g_m12_m12_p12.mem"}, y_ref, 0, count-1);
    drive_stream(count, 256, 0, 0, 0, 24);
  endtask

  task automatic reset_in_flight();
    run_name = "reset in flight";
    reset_dut();
    @(negedge clk);
    sample_in = 24'h800000;
    in_valid = 1;
    @(negedge clk);
    in_valid = 0;
    repeat (40) @(negedge clk);
    if (accepted != 1 || received != 0 || ready !== 1'b0)
      $fatal(1, "reset test did not reach an active convolution");
    reset_dut();
    repeat (LATENCY+1) @(negedge clk);
    if (accepted != 0 || received != 0 || ready !== 1'b1)
      $fatal(1, "reset failed to cancel pending result");
    $display("PASS reset in flight");
  endtask

  initial begin
    if (!$value$plusargs("vec=%s", vector_dir)) vector_dir = "../01_tb/vectors";
    if ($test$plusargs("trace")) begin
      $dumpfile("lab3_impulse.vcd");
      $dumpvars(1, dut);
      $dumpvars(1, dut.u_lab3_eq_split);
    end
    $readmemh("../00_src/coeffs/gain_lut_q4_14.mem", gain_ref);
    reset_in_flight();
    run_signal("impulse", 1024);
    if ($test$plusargs("impulse_only")) $finish;
    run_signal("tones_low_no_sat", 4096);
    run_signal("tones_100_1k_10k", 4096);
    run_signal("chirp_20_20k", 8192);
    run_signal("noise_fullscale", 4096);
    run_signal("square_1k_fullscale", 4096);

    run_name = "dynamic gains, back-to-back frames";
    load_bands("tones_low_no_sat", 4096);
    for (int n = 0; n < 1024; n++) y_ref[n] = mixed_sample(n);
    drive_stream(1024, 254, 1, 0, 0, 0);
    $display("PASS LAB3 equalizer: %0d stream runs, %0d samples", total_runs, total_samples);
    $finish;
  end
endmodule
