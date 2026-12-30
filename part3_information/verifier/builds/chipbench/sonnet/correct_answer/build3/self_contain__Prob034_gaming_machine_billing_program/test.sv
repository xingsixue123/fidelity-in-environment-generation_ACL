`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg        rst_n, set, boost;
  reg  [9:0] money;
  wire [9:0] r_remain, d_remain;
  wire       r_yellow, r_red, d_yellow, d_red;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                 .remain(r_remain), .yellow(r_yellow), .red(r_red));
  TopModule dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                 .remain(d_remain), .yellow(d_yellow), .red(d_red));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  // The prompt only says "reset to initial state": while reset is active (and until the first clock edge after it
  // is released) remain and yellow are compared (0), but the level of red is left open (it only has to be a known
  // 0/1 value).  From the first edge after reset on, red = status of the (zero) balance seen by that edge (1), compared.
  reg pend = 1'b0;
  always @(negedge rst_n) pend = 1'b1;
  always @(posedge clk) if (rst_n === 1'b1 && pend) pend = 1'b0;

  task automatic check;
    reg ok;
    begin
      if (chk_en) begin
        samples = samples + 1;
        ok = (r_remain === d_remain) && (r_yellow === d_yellow);
        if (pend) ok = ok && (d_red === 1'b0 || d_red === 1'b1);
        else      ok = ok && (r_red === d_red);
        if (!ok) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst_n=%b set=%b boost=%b money=%0d | ref remain=%0d y=%b r=%b | dut remain=%0d y=%b r=%b",
                     $time, rst_n, set, boost, money, r_remain, r_yellow, r_red, d_remain, d_yellow, d_red);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #30000000; $display("TIMEOUT"); $finish; end

  // ---------------- helpers: every task starts and ends at posedge+1 ----------------
  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  // one clock cycle with the given inputs.  A charge is clamped so that the 10-bit balance never overflows
  // (the prompt does not define overflow); the clamp uses the reference balance (not the DUT's).
  task automatic cyc(input s, input [9:0] m, input b);
    reg [9:0] mm;
    begin
      mm = m;
      if (s && (r_remain + {1'b0, mm} > 11'd1023)) mm = 10'd1023 - r_remain;
      set = s; money = mm; boost = b;
      run(1);
    end
  endtask

  // idle cycle: no set, random money value on the bus (must be ignored)
  task automatic idle(input integer n, input b);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) cyc(1'b0, $urandom_range(0, 1023), b);
    end
  endtask

  task automatic charge(input [9:0] m, input b);
    begin cyc(1'b1, m, b); end
  endtask

  // asynchronous reset: assert at posedge+a, stay low for 'hold' edges (0 = glitch without a clock edge inside),
  // release 'rel' ns after the last held edge, then pass one edge with reset released (inputs as currently set)
  task automatic do_reset(input integer a, input integer hold, input integer rel);
    begin
      #(a-1) rst_n = 1'b0;
      if (hold == 0) begin
        #((a + rel > 9) ? (9 - a) : rel) rst_n = 1'b1;
      end else begin
        repeat (hold) @(posedge clk);
        #(rel) rst_n = 1'b1;
      end
      @(posedge clk); #1;
    end
  endtask

  // reset with random inputs on the bus (set/boost/money active during the reset edges, must be ignored)
  task automatic reset_busy(input integer a, input integer hold, input integer rel);
    begin
      set = $urandom_range(0, 1); boost = $urandom_range(0, 1); money = $urandom_range(0, 1023);
      if (set && money > 10'd600) money = 10'd600;
      do_reset(a, hold, rel);
    end
  endtask

  // random cycle.  ps = set probability (/256), mag selects the charge size, pb = boost probability (/256)
  task automatic rcyc(input integer ps, input integer mag, input integer pb, input integer bmode);
    reg s, b;
    reg [9:0] m;
    begin
      s = ($urandom_range(0, 255) < ps);
      case (mag)
        0: m = $urandom_range(0, 3);
        1: m = $urandom_range(0, 12);
        2: m = $urandom_range(0, 40);
        3: m = $urandom_range(0, 200);
        4: m = $urandom_range(0, 1023);
        default: m = $urandom_range(0, 1023);
      endcase
      if (!s) m = $urandom_range(0, 1023);
      if (bmode == 0) b = ($urandom_range(0, 255) < pb);
      else if (bmode == 1) b = boost;                            // sticky: flips with prob pb
      else b = 1'b0;
      if (bmode == 1 && ($urandom_range(0, 255) < pb)) b = ~boost;
      cyc(s, m, b);
    end
  endtask

  task automatic rnd(input integer n, input integer ps, input integer mag, input integer pb, input integer bmode);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) rcyc(ps, mag, pb, bmode);
    end
  endtask

  integer k, j, s0, bm, m1, h;

  initial begin
    rst_n = 1'b1; set = 1'b0; boost = 1'b0; money = 10'd0;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    set = 1'b1; money = 10'd77; boost = 1'b1;    // charge request while in reset: must be ignored
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;
    // ---------- 1. empty machine: balance 0, normal and boost, flags after the first edge
    idle(4, 1'b0);
    idle(4, 1'b1);
    idle(3, 1'b0);
    // ---------- 2. charge 25 in normal mode, run down to 0 and beyond (hold at 0)
    charge(25, 1'b0);
    idle(30, 1'b0);
    // charge 25 with boost: 25,23,...,1 then holds at 1 (cannot deduct 2)
    charge(25, 1'b1);
    idle(16, 1'b1);
    idle(3, 1'b0);              // 1 -> 0 in normal mode
    idle(3, 1'b1);              // 0 holds
    // ---------- 3. boost toggling at the low end
    for (k = 0; k < 6; k = k + 1) begin
      charge(k, 1'b0);
      for (j = 0; j < 8; j = j + 1) cyc(1'b0, $urandom_range(0, 1023), j[0]);
      for (j = 0; j < 8; j = j + 1) cyc(1'b0, $urandom_range(0, 1023), ~j[0]);
      idle(2, 1'b0);
    end
    // ---------- 4. set with boost: money added, NO deduction; back-to-back charges; set with money 0
    charge(100, 1'b1);
    charge(100, 1'b1);
    charge(0, 1'b1);
    charge(0, 1'b0);
    charge(7, 1'b1);
    charge(1, 1'b0);
    idle(5, 1'b1);
    charge(3, 1'b1);
    charge(3, 1'b1);
    idle(10, 1'b1);
    for (k = 0; k < 12; k = k + 1) charge(k, k[0]);
    idle(30, 1'b1);
    idle(70, 1'b0);
    // ---------- 5. every start value 0..40 / both modes / several boost patterns, run to the end
    for (s0 = 0; s0 <= 40; s0 = s0 + 1) begin
      for (bm = 0; bm < 5; bm = bm + 1) begin
        if (bm == 0) begin
          // charge only, drain
        end
        charge(s0, bm[0]);
        for (j = 0; j < 26 + s0; j = j + 1) begin
          case (bm)
            0: cyc(1'b0, $urandom_range(0, 1023), 1'b0);
            1: cyc(1'b0, $urandom_range(0, 1023), 1'b1);
            2: cyc(1'b0, $urandom_range(0, 1023), j[0]);
            3: cyc(1'b0, $urandom_range(0, 1023), $urandom_range(0, 1));
            default: cyc(1'b0, $urandom_range(0, 1023), (j % 3) == 0);
          endcase
        end
      end
    end
    // ---------- 6. thresholds around 10 (yellow) and 1/2 (red): charge x, observe, in both modes
    for (s0 = 7; s0 <= 13; s0 = s0 + 1) begin
      charge(s0, 1'b0); idle(s0 + 2, 1'b0);
      charge(s0, 1'b1); idle(s0 / 2 + 2, 1'b1);
      charge(s0, 1'b1); idle(s0 / 2 + 2, 1'b0);
      charge(s0, 1'b0); idle(s0 / 2 + 2, 1'b1); idle(s0 + 2, 1'b0);
    end
    // ---------- 7. large balances, extremes (no overflow)
    charge(1023, 1'b0);
    idle(5, 1'b0);
    charge(0, 1'b0);
    charge(0, 1'b1);
    idle(5, 1'b1);
    charge(1023, 1'b1);          // clamped to 1023 - remain
    idle(3, 1'b1);
    charge(500, 1'b0); charge(500, 1'b1); idle(10, 1'b1);
    charge(1000, 1'b0);
    idle(40, 1'b0);
    idle(40, 1'b1);
    // exact fill to 1023 then drain through the whole range in both modes
    do_reset(3, 1, 4);
    charge(1023, 1'b0);
    for (k = 0; k < 520; k = k + 1) cyc(1'b0, 10'd0, 1'b1);       // 1023 -> 1 ... in boost
    idle(4, 1'b0);
    charge(1023, 1'b0);
    for (k = 0; k < 1030; k = k + 1) cyc(1'b0, 10'd0, 1'b0);
    // ---------- 8. resets in the middle of operation (inputs idle / busy), every phase of the clock
    for (k = 0; k < 60; k = k + 1) begin
      charge(5 + (k % 20), k[0]);
      idle(k % 7, k[1]);
      h = k % 4;
      if (k % 3 == 0) begin
        set = 1'b0; money = 10'd0; boost = k[1];
        do_reset(2 + (k % 7), h, (h == 0) ? 1 + (k % 3) : 1 + (k % 8));
      end else
        reset_busy(2 + (k % 7), h, (h == 0) ? 1 + (k % 3) : 1 + (k % 8));
      // right after the reset: see the flags and the first charge
      idle(k % 3, k[2]);
      charge(3 + (k % 5), k[0]);
      idle(12, k[0]);
    end
    // reset glitches while the balance is large (all 8 phases) and while yellow/red are on
    for (k = 0; k < 40; k = k + 1) begin
      charge(30, 1'b0);
      idle(1 + (k % 30), k[0]);
      set = 1'b0; money = 10'd1; boost = k[0];
      do_reset(2 + (k % 7), 0, 1 + (k % 2));
      idle(3, k[1]);
    end
    // reset held for several edges with changing inputs, released between edges
    for (k = 0; k < 20; k = k + 1) begin
      charge(50, k[0]); idle(5, 1'b0);
      #1 rst_n = 1'b0;
      for (j = 0; j < 4 + (k % 3); j = j + 1) begin
        set = $urandom_range(0, 1); boost = $urandom_range(0, 1); money = $urandom_range(1, 100); run(1);
      end
      #(k % 7) rst_n = 1'b1;
      set = k[0]; money = 10'd9; boost = k[1];     // the edge right after the release already sees these
      run(1);
      idle(12, k[2]);
    end
    // ---------- 9. constrained random with different densities / magnitudes / boost behaviour
    do_reset(4, 1, 5);
    rnd(1500, 20,   1, 128, 0);
    rnd(1500,  8,   1, 128, 0);
    rnd(1500,  4,   2, 128, 0);
    rnd(1500,  3,   1,  20, 1);
    rnd(1500, 12,   0,  60, 1);
    rnd(1000, 60,   0, 128, 0);
    rnd(1000, 128,  1, 128, 0);
    rnd(1000, 255,  1, 128, 0);
    rnd(1500,  2,   3, 128, 0);
    rnd(1500,  1,   4,  64, 1);
    rnd(1500,  6,   2, 255, 0);
    rnd(1500,  6,   2,   0, 0);
    rnd(2000, 30,   2, 100, 0);
    // ---------- 10. random with random resets
    for (j = 0; j < 400; j = j + 1) begin
      rnd($urandom_range(1, 60), $urandom_range(0, 40), $urandom_range(0, 3), $urandom_range(0, 255), $urandom_range(0, 1));
      h = $urandom_range(0, 3);
      reset_busy($urandom_range(2, 8), h, (h == 0) ? 1 : $urandom_range(1, 8));
      rnd($urandom_range(0, 12), $urandom_range(0, 80), $urandom_range(0, 2), $urandom_range(0, 255), 0);
    end
    rnd(2000, 10, 1, 128, 0);
    idle(5, 1'b0);
    $finish;
  end
endmodule
