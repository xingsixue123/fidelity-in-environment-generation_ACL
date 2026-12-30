`timescale 1ns/1ps
// Tolerant testbench for the iterative LCM / GCD unit.
// The prompt does not fix how many clock cycles the iterative reduction needs, nor what happens to vld_in while the
// unit is busy, nor the reset kind (sync/async), nor the value of lcm_out/mcd_out while vld_out is low.  Therefore:
//   * only valid operations are issued: A,B in 1..255, vld_in high for exactly one cycle, only while the unit is idle
//     (the next operation is issued after a generous window of 4*(steps+3)+30 clocks, steps = number of subtractive
//     Euclid steps), A/B carry random (non-zero) garbage in every cycle in which vld_in is low
//   * every operation must produce exactly ONE vld_out pulse, exactly one cycle wide, inside that window
//   * lcm_out / mcd_out are compared (against an independently computed LCM/GCD) in the cycle(s) in which vld_out is
//     high, at two sample points per cycle; vld_out must be 0/1 (never X) and constant within the cycle
//   * vld_out must be 0 whenever no operation is in flight (idle, after the window, while reset is applied and after a
//     reset that aborted an operation); the cycle in which reset has just been asserted is not compared (sync/async)
//   * the reference model RefModule is monitored by the very same checker (it is not compared cycle by cycle)
module rfx_lcm_mon #(parameter ID = 0) (
  input             clk,
  input             rst_n,
  input             vld_in,
  input             vld_out,
  input      [15:0] lcm,
  input      [7:0]  mcd,
  input      [15:0] exp_l,
  input      [7:0]  exp_g,
  input      [31:0] win,
  input             chk_en,
  output reg [31:0] errors,
  output reg [31:0] samples
);
  reg        rst_e = 1'bx;               // reset level seen by the most recent clock edge
  reg        vi_e  = 1'b0;
  reg        busy  = 1'b0;               // an operation is in flight
  reg        got   = 1'b0;               // its pulse has been seen
  reg        pl    = 1'b0;               // the pulse of this cycle is the legal pulse of the operation
  reg        skip;
  reg        v1, v2;
  reg [15:0] l1;
  reg [7:0]  g1;
  reg [15:0] el;
  reg [7:0]  eg;
  integer    age = 0, wl = 0;

  initial begin errors = 0; samples = 0; end

  task automatic bad(input [255:0] what);
    begin
      errors = errors + 1;
      if (errors <= 10)
        $display("ERR[%0d] t=%0t %0s : exp lcm=%0d gcd=%0d | vld_out=%b lcm=%0d mcd=%0d (rst_n=%b busy=%b got=%b age=%0d)",
                 ID, $time, what, el, eg, vld_out, lcm, mcd, rst_n, busy, got, age);
    end
  endtask

  task automatic cmp(input [15:0] l, input [7:0] g);
    begin
      samples = samples + 1;
      if (l !== el) bad("lcm_out wrong while vld_out is high");
      if (g !== eg) bad("mcd_out wrong while vld_out is high");
    end
  endtask

  always @(posedge clk) begin
    rst_e = rst_n;
    vi_e  = vld_in;
    el = exp_l; eg = exp_g;
    #4;
    v1 = vld_out; l1 = lcm; g1 = mcd;
    // reset asserted after this edge (between the edges): sync and async designs may differ -> not compared
    skip = (rst_e === 1'b1) && (rst_n === 1'b0);
    if (rst_e === 1'b1 && vi_e === 1'b1) begin     // the edge captured an operation
      busy = 1'b1; got = 1'b0; age = 0; wl = win;
    end
    if (skip || rst_e === 1'b0) begin busy = 1'b0; got = 1'b0; end   // an applied reset aborts the operation
    pl = 1'b0;
    if (chk_en && !skip) begin
      samples = samples + 1;
      if (rst_e === 1'b0) begin
        if (v1 !== 1'b0) bad("vld_out must be 0 while reset is applied");
      end else if (v1 !== 1'b0 && v1 !== 1'b1) begin
        bad("vld_out is X/Z");
      end else if (v1 === 1'b1) begin
        if (busy && !got) begin pl = 1'b1; got = 1'b1; cmp(l1, g1); end
        else bad("unexpected (or second / longer than one cycle) vld_out pulse");
      end
    end
    #5;
    v2 = vld_out;
    if (chk_en && !skip) begin
      samples = samples + 1;
      if (v2 !== v1) bad("vld_out changed within a clock cycle");
      else if (v2 === 1'b1 && pl) cmp(lcm, mcd);
    end
    if (busy) begin
      age = age + 1;
      if (age >= wl) begin
        if (chk_en && !got) bad("no vld_out pulse within the allowed window");
        busy = 1'b0; got = 1'b0;
      end
    end
  end
endmodule

module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg        rst_n  = 1'b0;
  reg        vld_in = 1'b0;
  reg  [7:0] A      = 8'd1;
  reg  [7:0] B      = 8'd1;
  reg        chk_en = 1'b0;

  reg [15:0] exp_l = 16'd0;
  reg [7:0]  exp_g = 8'd0;
  reg [31:0] win   = 32'd100;

  wire [15:0] lcm_r, lcm_d;
  wire [7:0]  mcd_r, mcd_d;
  wire        vo_r,  vo_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                  .lcm_out(lcm_r), .mcd_out(mcd_r), .vld_out(vo_r));
  TopModule dut0 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                  .lcm_out(lcm_d), .mcd_out(mcd_d), .vld_out(vo_d));

  wire [31:0] err_d, smp_d, err_r, smp_r;
  rfx_lcm_mon #(.ID(1)) mon_d (.clk(clk), .rst_n(rst_n), .vld_in(vld_in), .vld_out(vo_d), .lcm(lcm_d), .mcd(mcd_d),
                               .exp_l(exp_l), .exp_g(exp_g), .win(win), .chk_en(chk_en), .errors(err_d), .samples(smp_d));
  rfx_lcm_mon #(.ID(0)) mon_r (.clk(clk), .rst_n(rst_n), .vld_in(vld_in), .vld_out(vo_r), .lcm(lcm_r), .mcd(mcd_r),
                               .exp_l(exp_l), .exp_g(exp_g), .win(win), .chk_en(chk_en), .errors(err_r), .samples(smp_r));

  // a failing reference model is an environment bug: it is reported as mismatches too
  final $display("Mismatches: %0d in %0d samples", err_d + err_r, smp_d);

  // ------------------------------------------------------------ helpers
  function automatic integer gcd_f(input integer a, input integer b);
    integer x, y;
    begin
      x = a; y = b;
      while (y != 0) begin integer t; t = x % y; x = y; y = t; end
      gcd_f = x;
    end
  endfunction

  // number of subtractive Euclid steps
  function automatic integer est_steps(input integer a, input integer b);
    integer x, y, n;
    begin
      x = a; y = b; n = 0;
      while (x != y && x != 0 && y != 0) begin
        if (x > y) x = x - y; else y = y - x;
        n = n + 1;
      end
      est_steps = n;
    end
  endfunction

  task automatic garbage;
    begin A = $urandom_range(255, 1); B = $urandom_range(255, 1); end
  endtask

  // all stimulus tasks are called at posedge+1 and return at posedge+1
  task automatic wait_cycles(input integer n);
    begin repeat (n) begin @(posedge clk); #1; garbage; end end
  endtask

  task automatic set_exp(input integer a, input integer b);
    integer g;
    begin
      g = gcd_f(a, b);
      exp_g = g;
      exp_l = (a / g) * b;
      win   = 4 * (est_steps(a, b) + 3) + 30;
    end
  endtask

  // one operation: vld_in is high for exactly one cycle, A/B are garbage before and after
  task automatic issue(input integer a, input integer b);
    begin
      set_exp(a, b);
      vld_in = 1'b1; A = a; B = b;
      @(posedge clk); #1;
      vld_in = 1'b0; garbage;
    end
  endtask

  integer nops = 0;
  task automatic do_op(input integer a, input integer b);
    begin
      nops = nops + 1;
      issue(a, b);
      wait_cycles(win + 2);
    end
  endtask

  // reset for h edges (asserted / released at posedge+1)
  task automatic do_reset(input integer h);
    begin
      rst_n = 1'b0;
      repeat (h) begin @(posedge clk); #1; garbage; end
      rst_n = 1'b1;
    end
  endtask

  // operation aborted by a reset k cycles after the capturing edge; no pulse may appear afterwards
  task automatic do_abort(input integer a, input integer b, input integer k, input integer h);
    begin
      issue(a, b);
      wait_cycles(k);
      do_reset(h);
      wait_cycles(win + 2);
    end
  endtask

  // vld_in and reset asserted together: reset wins, no operation may start
  task automatic do_rst_vld(input integer a, input integer b, input integer h);
    begin
      set_exp(a, b);
      vld_in = 1'b1; A = a; B = b; rst_n = 1'b0;
      @(posedge clk); #1;
      vld_in = 1'b0; garbage;
      repeat (h - 1) begin @(posedge clk); #1; garbage; end
      rst_n = 1'b1;
      wait_cycles(win + 2);
    end
  endtask

  // ------------------------------------------------------------ main stimulus
  integer i, j, g, x, y, c, k;
  initial begin
    // initial reset: low from time 0 over three edges, released at posedge+1
    @(posedge clk); @(posedge clk); #1; chk_en = 1'b1;
    @(posedge clk); #1;
    rst_n = 1'b1;
    wait_cycles(40);                         // idle with garbage inputs: no pulse may appear

    // ---- directed pairs
    do_op(1, 1);     do_op(255, 255); do_op(7, 7);     do_op(128, 128);
    do_op(12, 18);   do_op(18, 12);   do_op(48, 36);   do_op(36, 48);
    do_op(255, 254); do_op(254, 255); do_op(1, 255);   do_op(255, 1);
    do_op(2, 255);   do_op(255, 2);   do_op(2, 4);     do_op(4, 2);
    do_op(12, 4);    do_op(4, 12);    do_op(255, 5);   do_op(5, 255);
    do_op(255, 85);  do_op(85, 255);  do_op(255, 51);  do_op(170, 255);
    do_op(100, 50);  do_op(200, 100); do_op(35, 14);   do_op(221, 17);
    do_op(17, 221);  do_op(128, 64);  do_op(64, 128);  do_op(128, 2);
    do_op(2, 128);   do_op(251, 241); do_op(241, 251); do_op(251, 2);
    do_op(254, 127); do_op(127, 254); do_op(250, 125); do_op(200, 150);
    do_op(240, 180); do_op(180, 240); do_op(1, 2);     do_op(2, 1);
    do_op(1, 3);     do_op(3, 1);     do_op(2, 3);     do_op(3, 2);
    do_op(253, 255); do_op(255, 253); do_op(16, 240);  do_op(240, 16);
    do_op(1, 254);   do_op(254, 1);   do_op(1, 128);   do_op(128, 1);
    do_op(129, 127); do_op(127, 129); do_op(255, 128); do_op(128, 255);
    do_op(3, 255);   do_op(255, 3);   do_op(15, 255);  do_op(255, 17);
    wait_cycles(300);                        // long idle with garbage inputs

    // ---- A or B = 1 (and 2) against a spread of values
    for (i = 0; i < 32; i = i + 1) begin
      x = (i < 16) ? (i + 1) : (255 - (i - 16) * 7);
      do_op(1, x); do_op(x, 1);
      do_op(2, x); do_op(x, 2);
    end

    // ---- exhaustive small and near-max squares, A==B for every value, every A against 255
    for (i = 1; i <= 14; i = i + 1)
      for (j = 1; j <= 14; j = j + 1) do_op(i, j);
    for (i = 242; i <= 255; i = i + 1)
      for (j = 242; j <= 255; j = j + 1) do_op(i, j);
    for (i = 1; i <= 255; i = i + 1) begin
      do_op(i, 255); do_op(255, i);
    end
    for (i = 1; i <= 255; i = i + 1) do_op(i, i);

    // ---- resets: every position of the iteration for a long and a short operation, several hold lengths
    do_reset(2);
    wait_cycles(3);
    do_abort(255, 1, 0, 2);
    do_op(255, 1);
    for (c = 0; c < 14; c = c + 1) begin
      do_abort(200 + c, 3, c, 2 + (c % 3));
      do_op(48 + c, 36);
    end
    for (c = 0; c < 8; c = c + 1) begin
      do_abort(100, 7, 20 * c + 1, 2);
      do_op(100, 7);
    end
    for (c = 0; c < 12; c = c + 1) begin     // short operation: reset at every cycle around the result
      do_abort(12, 18, c, 2); do_op(12, 18);
      do_abort(5, 5, c, 2);   do_op(5, 5);
      do_abort(1, 1, c, 3);   do_op(6, 4);
    end
    do_abort(250, 1, 3, 3);   do_op(9, 6);
    do_abort(250, 1, 100, 2); do_op(250, 1);
    // resets after the result has been delivered / in idle: no spurious pulse afterwards
    for (c = 0; c < 8; c = c + 1) begin
      issue(30 + c, 12);
      wait_cycles(est_steps(30 + c, 12) + c);
      do_reset(2 + (c % 2));
      wait_cycles(win + 2);
      do_op(30 + c, 12);
    end
    do_reset(3); wait_cycles(30);
    do_op(77, 33);
    // reset together with vld_in, and operation in the first cycle after the release
    do_rst_vld(12, 18, 2); do_op(12, 18);
    do_rst_vld(255, 1, 3); do_op(255, 1);
    do_rst_vld(7, 7, 2);   do_op(8, 12);
    for (c = 0; c < 6; c = c + 1) begin
      do_reset(2 + (c % 3));
      do_op(40 + c, 24);                     // vld_in right in the cycle after reset was released
    end
    // reset in the middle of a long run with different operands afterwards
    for (c = 0; c < 20; c = c + 1) begin
      do_abort($urandom_range(255, 100), $urandom_range(4, 1), $urandom_range(40, 0), 2 + ($urandom % 3));
      do_op($urandom_range(255, 1), $urandom_range(255, 1));
    end

    // ---- random operations: uniform
    for (i = 0; i < 700; i = i + 1) do_op($urandom_range(255, 1), $urandom_range(255, 1));
    // ---- random operations with a common factor
    for (i = 0; i < 700; i = i + 1) begin
      g = $urandom_range(60, 1);
      x = $urandom_range(255 / g, 1);
      y = $urandom_range(255 / g, 1);
      do_op(g * x, g * y);
    end
    // ---- near-equal and small/large mixtures, with random idle gaps in front
    for (i = 0; i < 250; i = i + 1) begin
      x = $urandom_range(255, 1);
      y = x + $urandom_range(6, -6);
      if (y < 1) y = 1;
      if (y > 255) y = 255;
      wait_cycles($urandom % 4);
      do_op(x, y);
    end
    for (i = 0; i < 250; i = i + 1) begin
      wait_cycles($urandom % 3);
      if ($urandom & 1) do_op($urandom_range(16, 1), $urandom_range(255, 1));
      else              do_op($urandom_range(255, 1), $urandom_range(16, 1));
    end
    // ---- random with random aborts interleaved
    for (i = 0; i < 80; i = i + 1) begin
      x = $urandom_range(255, 1); y = $urandom_range(255, 1);
      if (est_steps(x, y) > 12) do_abort(x, y, $urandom_range(10, 0), 2 + ($urandom % 3));
      do_op($urandom_range(255, 1), $urandom_range(255, 1));
    end
    wait_cycles(20);
    #20;
    $finish;
  end

  initial begin
    #60000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
