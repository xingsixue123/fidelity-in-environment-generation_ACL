`timescale 1ns/1ps
// Testbench for the sequential LCM/GCD calculator (A, B in 1..255, one operation at a time).
// Clock period 10 (posedge at 5,15,..). Inputs change at posedge+2; outputs compared at +1, +3, +9.
// vld_out is compared in every cycle; lcm_out/mcd_out only in cycles in which the reference vld_out is 1
// (their value while vld_out=0 is not specified).  The spec only says rst_n is "active-low reset"
// (sync/async not stated): in the cycle where rst_n falls the checks at +3/+9 are skipped and every reset
// is held across >=1 clock edge.  New operations are only started when idle (never while busy).
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg        vld_in;
  reg  [7:0] A, B;
  wire [15:0] lcm_ref, lcm_dut;
  wire [7:0]  mcd_ref, mcd_dut;
  wire        vld_ref, vld_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                   .lcm_out(lcm_ref), .mcd_out(mcd_ref), .vld_out(vld_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                   .lcm_out(lcm_dut), .mcd_out(mcd_dut), .vld_out(vld_dut));

  integer errors  = 0;
  integer samples = 0;
  reg     mask    = 1'b0;   // 1 in the cycle in which rst_n has just been asserted

  task automatic check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 1'b0;
      if (!mask) begin
        if (vld_ref !== 1'bx && vld_ref !== vld_dut) bad = 1'b1;
        if (vld_ref === 1'b1 && (lcm_ref !== lcm_dut || mcd_ref !== mcd_dut)) bad = 1'b1;
      end
      if (bad) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b vld_in=%b A=%0d B=%0d | vld ref=%b dut=%b | lcm ref=%0d dut=%0d | mcd ref=%0d dut=%0d",
                   $time, rst_n, vld_in, A, B, vld_ref, vld_dut, lcm_ref, lcm_dut, mcd_ref, mcd_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    mask = 1'b0;
    #1 check;
    #2 check;
    #6 check;
  end

  reg [31:0] seed = 32'h1c3_0013;
  function automatic integer rndn(input integer n);   // 0..n-1
    reg [31:0] t;
    begin
      t = $random(seed);
      rndn = t[30:0] % n;
    end
  endfunction

  // one clock cycle of stimulus: wait for the edge, then change inputs at +2
  task automatic step(input r, input v, input [7:0] a, input [7:0] b);
    begin
      @(posedge clk); #2;
      if (rst_n !== 1'b0 && r === 1'b0) mask = 1'b1;
      rst_n = r; vld_in = v; A = a; B = b;
    end
  endtask

  // same as step but applied immediately (no wait for the next edge): used to hit a given cycle exactly
  task automatic step_now(input r, input v, input [7:0] a, input [7:0] b);
    begin
      if (rst_n !== 1'b0 && r === 1'b0) mask = 1'b1;
      rst_n = r; vld_in = v; A = a; B = b;
    end
  endtask

  // idle cycle with garbage (non-zero) data on A/B
  task automatic idle;
    begin step(1'b1, 1'b0, 1 + rndn(255), 1 + rndn(255)); end
  endtask

  // start an operation: vld_in high for exactly one cycle
  task automatic start(input [7:0] a, input [7:0] b);
    begin step(1'b1, 1'b1, a, b); end
  endtask

  // wait (bounded) until the reference shows vld_out, then a random gap of idle cycles
  task automatic finish_op;
    integer c, g;
    begin
      c = 0;
      idle;
      while (vld_ref !== 1'b1 && c < 3000) begin idle; c = c + 1; end
      g = rndn(6);
      if (g > 2) g = 0;
      repeat (g) idle;
    end
  endtask

  task automatic op(input [7:0] a, input [7:0] b);
    begin start(a, b); finish_op; end
  endtask

  // operation interrupted by a reset j cycles after the vld_in cycle; reset held 1 or 2 cycles
  task automatic op_reset(input [7:0] a, input [7:0] b, input integer j, input integer hold);
    integer i;
    begin
      start(a, b);
      for (i = 0; i < j; i = i + 1) idle;
      repeat (hold) step(1'b0, 1'b0, 1 + rndn(255), 1 + rndn(255));
      idle; idle;
    end
  endtask

  integer i, j, a, b, g, n;
  initial begin
    rst_n = 1'b0; vld_in = 1'b0; A = 8'd1; B = 8'd1;
    step(0, 0, 8'd3, 8'd5);
    step(0, 1, 8'd12, 8'd18);          // vld_in during reset is ignored
    step(0, 0, 8'd0, 8'd0);
    step(1, 0, 8'd7, 8'd9);
    idle; idle; idle;
    // outputs must stay quiet while idle (vld_out low)
    repeat (10) idle;

    // directed operations
    op(12, 18);
    op(8'd255, 8'd255);
    op(1, 1);
    op(1, 255);
    op(255, 1);
    op(254, 255);
    op(255, 254);
    op(128, 255);
    op(255, 128);
    op(250, 25);
    op(25, 250);
    op(17, 255);
    op(255, 170);
    op(170, 255);
    op(97, 89);
    op(89, 97);
    op(200, 100);
    op(100, 200);
    op(240, 180);
    op(180, 240);
    op(5, 5);
    op(64, 64);
    op(2, 254);
    op(254, 2);
    op(231, 143);    // 7*33, 11*13 -> gcd 11
    op(143, 231);
    op(255, 3); op(3, 255); op(255, 5); op(5, 255);
    op(2, 3); op(3, 2); op(13, 8); op(8, 13);
    // back-to-back operations with minimum spacing
    for (i = 0; i < 12; i = i + 1) begin start(3 + i * 7, 5 + i * 11); idle; n = 0; while (vld_ref !== 1'b1 && n < 3000) begin idle; n = n + 1; end end
    idle; idle; idle;

    // all pairs of small operands
    for (a = 1; a <= 22; a = a + 1)
      for (b = 1; b <= 22; b = b + 1) op(a, b);

    // resets (held across clock edges) at every point of an operation
    for (j = 0; j <= 14; j = j + 1) begin
      op_reset(8'd30, 8'd45, j, 1 + (j % 2));
      op(8'd9, 8'd6);
    end
    for (j = 0; j <= 40; j = j + 1) begin
      op_reset(8'd97, 8'd3, j, 1 + (j % 2));
      op(8'd9, 8'd6);
    end
    for (j = 0; j <= 12; j = j + 1) begin
      op_reset(8'd7, 8'd7, j, 1 + (j % 2));
      op(8'd14, 8'd21);
    end
    for (j = 0; j <= 12; j = j + 1) begin
      op_reset(8'd1, 8'd1, j, 1);
      op(8'd10, 8'd4);
    end
    for (j = 0; j < 40; j = j + 1) begin
      a = 1 + rndn(255); b = 1 + rndn(255);
      op_reset(a, b, rndn(60), 1 + rndn(2));
      op(1 + rndn(255), 1 + rndn(255));
    end
    // reset in the very cycle vld_in is applied (reset wins), then a normal operation
    step(0, 1, 8'd20, 8'd30); idle; idle; idle; idle; idle;
    step(0, 1, 8'd20, 8'd30); step(0, 1, 8'd20, 8'd30); idle; idle; idle; idle; idle; idle;
    op(20, 30);
    // reset in the very cycle in which vld_out is high (several operations), then one cycle later
    for (i = 0; i < 4; i = i + 1) begin
      start(24 + i, 36 + i);
      idle;
      n = 0;
      while (vld_ref !== 1'b1 && n < 3000) begin idle; n = n + 1; end
      step_now(1'b0, 1'b0, 8'd3, 8'd3);
      if (i % 2) step(0, 0, 8'd3, 8'd3);
      idle; idle;
      op(18 + i, 12);
    end
    for (i = 0; i < 3; i = i + 1) begin
      start(15, 25 + i);
      idle;
      n = 0;
      while (vld_ref !== 1'b1 && n < 3000) begin idle; n = n + 1; end
      idle;
      step(0, 0, 8'd3, 8'd3);
      idle; idle;
      op(18 + i, 12);
    end
    // operands with a common factor
    for (i = 0; i < 150; i = i + 1) begin
      g = 1 + rndn(30);
      a = g * (1 + rndn(255 / g));
      b = g * (1 + rndn(255 / g));
      op(a, b);
    end
    // one divides the other
    for (i = 0; i < 60; i = i + 1) begin
      g = 1 + rndn(60);
      n = 1 + rndn(255 / g);
      if (i % 2) op(g, g * n); else op(g * n, g);
    end
    // uniformly random operands
    for (i = 0; i < 700; i = i + 1) op(1 + rndn(255), 1 + rndn(255));
    // random operands with random resets in the middle
    for (i = 0; i < 40; i = i + 1) begin
      op_reset(1 + rndn(255), 1 + rndn(255), rndn(40), 1 + rndn(2));
      op(1 + rndn(100), 1 + rndn(100));
    end
    idle; idle; idle; idle;
    @(posedge clk); #20;
    $finish;
  end

  initial begin #400_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
