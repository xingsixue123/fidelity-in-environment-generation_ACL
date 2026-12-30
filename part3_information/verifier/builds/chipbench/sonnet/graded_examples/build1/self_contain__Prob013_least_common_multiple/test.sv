`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                // posedge at 5, 15, 25, ...

  reg         rst_n;
  reg  [7:0]  A, B;
  reg         vld_in;
  wire [15:0] lcm_ref, lcm_dut;
  wire [7:0]  mcd_ref, mcd_dut;
  wire        vld_ref, vld_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                   .lcm_out(lcm_ref), .mcd_out(mcd_ref), .vld_out(vld_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                   .lcm_out(lcm_dut), .mcd_out(mcd_dut), .vld_out(vld_dut));

  function automatic bit mism(input [31:0] r, input [31:0] d);   // bits where r is X/Z are don't-care
    mism = 0;
    if (r !== d)
      for (int i = 0; i < 32; i++)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  // reset style is not fixed by the prompt (async/sync): do not compare from a change of rst_n until the next posedge
  reg pend = 1;
  always @(rst_n) pend = 1;
  always @(posedge clk) pend = 0;

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en && !pend) begin
      samples++;
      // vld_out is always compared; the data outputs are only meaningful (and compared) while vld_out is high
      if (mism({vld_ref}, {vld_dut}) || (vld_ref === 1'b1 && mism({lcm_ref, mcd_ref}, {lcm_dut, mcd_dut}))) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t vld ref=%b dut=%b | lcm ref=%0d dut=%0d | mcd ref=%0d dut=%0d",
                   $time, vld_ref, vld_dut, lcm_ref, lcm_dut, mcd_ref, mcd_dut);
      end
    end
  endtask
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // one clock cycle with these inputs (applied at posedge+2)
  task automatic step(input r_n, input v, input [7:0] a, input [7:0] b);
    begin
      @(posedge clk); #2;
      rst_n = r_n; vld_in = v; A = a; B = b;
    end
  endtask
  task automatic idle(input integer n);
    for (int i = 0; i < n; i++) step(1, 0, $urandom, $urandom);
  endtask

  // submit one operation (vld_in high for exactly one cycle, A/B garbage afterwards), then wait for the REF's vld_out
  // pulse (never the DUT's) and idle `gap` more cycles.  The next operation starts in the cycle after the vld_out cycle at the earliest.
  task automatic do_op(input [7:0] a, input [7:0] b, input integer gap);
    integer g;
    begin
      step(1, 1, a, b);
      step(1, 0, $urandom, $urandom);
      g = 0;
      while (vld_ref !== 1'b1 && g < 800) begin step(1, 0, $urandom, $urandom); g++; end
      idle(gap);
    end
  endtask

  // reset for n cycles (>= 1)
  task automatic do_reset(input integer n);
    for (int i = 0; i < n; i++) step(0, 0, $urandom, $urandom);
  endtask

  function automatic [7:0] rnd_val(input integer mode);
    // non-zero 8-bit values; different distributions
    reg [7:0] v;
    begin
      case (mode)
        0: v = $urandom;
        1: v = 1 + ($urandom % 16);
        2: v = 1 + ($urandom % 60);
        3: v = 255 - ($urandom % 8);
        default: v = $urandom;
      endcase
      if (v == 0) v = 1;
      rnd_val = v;
    end
  endfunction

  integer k, i, j, m, gg;
  reg [7:0] x, y, gcdv, fa, fb;
  initial begin
    rst_n = 0; vld_in = 0; A = 0; B = 0;
    repeat (3) step(0, 0, $urandom, $urandom);
    @(posedge clk); #4; chk_en = 1;
    step(1, 0, 0, 0);
    idle(3);

    // ---- directed operations (corner cases of 8-bit operands / 16-bit LCM) ----
    do_op(1, 1, 0);        do_op(2, 2, 1);        do_op(255, 255, 0);    do_op(1, 255, 2);
    do_op(255, 1, 0);      do_op(254, 255, 0);    do_op(255, 254, 3);    do_op(2, 254, 0);
    do_op(254, 2, 0);      do_op(12, 18, 0);      do_op(18, 12, 0);      do_op(21, 6, 1);
    do_op(6, 21, 0);       do_op(7, 13, 0);       do_op(13, 7, 0);       do_op(100, 75, 0);
    do_op(75, 100, 0);     do_op(240, 36, 0);     do_op(250, 125, 0);    do_op(125, 250, 0);
    do_op(17, 34, 0);      do_op(3, 9, 0);        do_op(9, 3, 0);        do_op(128, 64, 0);
    do_op(64, 128, 0);     do_op(255, 85, 0);     do_op(85, 255, 0);     do_op(253, 251, 0);
    do_op(251, 241, 0);    do_op(200, 100, 0);    do_op(1, 2, 0);        do_op(2, 1, 0);
    do_op(1, 128, 0);      do_op(128, 1, 0);      do_op(255, 128, 0);    do_op(128, 255, 0);
    do_op(15, 255, 0);     do_op(255, 15, 0);     do_op(16, 255, 0);
    // (zero operands are outside the spec: the subtractive algorithm never terminates for them, so they are not applied)
    idle(2);

    // ---- every pair 1..24 (576 operations) ----
    for (i = 1; i <= 24; i++)
      for (j = 1; j <= 24; j++)
        do_op(i[7:0], j[7:0], ((i * 7 + j) % 5 == 0) ? 2 : 0);

    // ---- reset in the middle of a computation, at every phase, 1..3 cycles long, then a fresh operation ----
    for (k = 0; k < 10; k++) begin
      step(1, 1, 8'd12, 8'd18);
      step(1, 0, $urandom, $urandom);
      idle(k);
      do_reset(1 + (k % 3));
      idle(1 + (k % 4));
      do_op(8'd30, 8'd20, 1);
    end
    for (k = 0; k < 4; k++) begin                       // equal operands: shortest possible computation
      step(1, 1, 8'd9, 8'd9);
      step(1, 0, $urandom, $urandom);
      idle(k);
      do_reset(1 + (k % 2));
      idle(2);
      do_op(8'd9, 8'd6, 0);
    end
    // reset during a long computation, then check nothing leaks out of the aborted operation
    for (k = 0; k < 6; k++) begin
      step(1, 1, 8'd255, 8'd1);
      step(1, 0, $urandom, $urandom);
      idle(5 + 40 * k);
      do_reset(2 + (k % 3));
      idle(300);                                        // the aborted operation would finish here if it were not cleared
      do_op(8'd44, 8'd33, 2);
    end
    // reset exactly while the REF shows vld_out (reset in the result cycle), and reset in the cycle right after it
    for (k = 0; k < 3; k++) begin
      step(1, 1, 8'd10, 8'd4);
      step(1, 0, $urandom, $urandom);
      gg = 0;
      while (vld_ref !== 1'b1 && gg < 100) begin step(1, 0, $urandom, $urandom); gg++; end
      if (k == 1) step(1, 0, $urandom, $urandom);
      do_reset(1 + k);
      idle(3);
      do_op(8'd10, 8'd4, 0);
    end

    // ---- constrained random: several operand distributions, variable idle gaps ----
    for (k = 0; k < 700; k++) begin
      m = k % 6;
      case (m)
        0: begin x = rnd_val(0); y = rnd_val(0); end
        1: begin x = rnd_val(1); y = rnd_val(1); end
        2: begin x = rnd_val(2); y = rnd_val(2); end
        3: begin x = rnd_val(3); y = rnd_val(3); end
        4: begin                                         // common factor
             gcdv = 1 + ($urandom % 15);
             fa = 1 + ($urandom % (255 / gcdv)); fb = 1 + ($urandom % (255 / gcdv));
             x = gcdv * fa; y = gcdv * fb;
           end
        default: begin                                   // one operand a multiple of the other
             x = 1 + ($urandom % 30);
             y = x * (1 + ($urandom % (255 / x)));
             if ($urandom % 2) begin fa = x; x = y; y = fa; end
           end
      endcase
      gg = ($urandom % 4 == 0) ? ($urandom % 6) : 0;
      do_op(x, y, gg);
      if (k % 97 == 96) begin                            // an occasional random reset between operations
        do_reset(1 + ($urandom % 3));
        idle(2);
      end
    end
    idle(5);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
