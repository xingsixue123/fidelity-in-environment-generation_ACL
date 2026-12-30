`timescale 1ns/1ps
// Pulse synchronizer testbench.  clk_fast period 10 ns, clk_slow period 100 ns.  Several independent
// "cases" (each with its own pair of clocks, its own RefModule/TopModule instances) run in parallel with
// different relative clock phases and different data_in drive offsets.  data_in is a one-fast-cycle wide pulse
// (sparse, >= 4 slow periods apart) driven at a fixed offset after a clk_fast rising edge.  Outputs are
// compared every 2 ns (never at a clock edge instant).  Clock edges of the two clocks never coincide
// and no input changes at a clock edge instant.
module rfx_case #(
  parameter real    FO   = 20.0,   // time of first clk_fast rising edge
  parameter real    SO   = 23.0,   // time of first clk_slow rising edge
  parameter real    DOFF = 0.3,    // data_in changes this long after a clk_fast rising edge
  parameter integer SEED = 1,
  parameter integer IDX  = 0
) (
  output reg [31:0] errors,
  output reg [31:0] samples,
  output reg        done
);
  reg clk_fast = 1'b0, clk_slow = 1'b0;
  reg rst_n, data_in;
  wire r_out, d_out;

  RefModule rm  (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(r_out));
  TopModule dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(d_out));

  initial begin #(FO) forever begin clk_fast = 1'b1; #5; clk_fast = 1'b0; #5; end end
  initial begin #(SO) forever begin clk_slow = 1'b1; #50; clk_slow = 1'b0; #50; end end

  // ---------------- checking ----------------
  reg chk_en = 1'b0;
  reg mask   = 1'b0;      // comparison suspended after a reset in the middle of an operation (until the pipeline is flushed)
  initial begin errors = 0; samples = 0; done = 1'b0; end

  initial begin
    #3.25;
    forever begin
      if (chk_en && (!rst_n || !mask)) begin
        samples = samples + 1;
        if (r_out !== d_out) begin
          errors = errors + 1;
          if (errors <= 3) $display("ERR case%0d t=%0t rst_n=%b data_in=%b ref=%b dut=%b", IDX, $time, rst_n, data_in, r_out, d_out);
        end
      end
      #2;
    end
  end

  // ---------------- local PRNG (independent of everything else) ----------------
  reg [31:0] st;
  function integer rr(input integer lo, input integer hi);
    begin
      st = st ^ (st << 13);
      st = st ^ (st >> 17);
      st = st ^ (st << 5);
      rr = lo + (st % (hi - lo + 1));
    end
  endfunction

  function real hv(input integer k);   // reset hold times (integer ns -> the release instant keeps the fractional part of the assertion)
    begin
      case (k)
        0: hv = 1.0;   1: hv = 2.0;   2: hv = 4.0;    3: hv = 7.0;
        4: hv = 9.0;   5: hv = 13.0;  6: hv = 25.0;   7: hv = 55.0;
        8: hv = 101.0; 9: hv = 150.0; default: hv = 230.0;
      endcase
    end
  endfunction

  function real dlyv(input integer k);
    begin
      case (k)
        0: dlyv = 0.13;  1: dlyv = 1.13;  2: dlyv = 6.13;  3: dlyv = 19.13;
        4: dlyv = 41.13; 5: dlyv = 63.13; 6: dlyv = 87.13; default: dlyv = 99.13;
      endcase
    end
  endfunction

  // ---------------- stimulus primitives ----------------
  task pulse_now;          // data_in high, sampled by exactly one clk_fast edge (the next one)
    begin data_in = 1'b1; @(posedge clk_fast); #(DOFF); data_in = 1'b0; end
  endtask

  task glitch;             // short high pulse between two clk_fast edges: never sampled
    begin @(posedge clk_fast); #2.1 data_in = 1'b1; #4.1 data_in = 1'b0; end
  endtask

  task to_pos(input integer m);   // wait for a slow edge, then m fast edges (+DOFF): m = 1..10 puts the sampling edge at every position inside a slow period
    begin @(posedge clk_slow); repeat (m) @(posedge clk_fast); #(DOFF); end
  endtask

  task rand_pulse;         // sparse pulse at a random position
    integer n;
    begin
      repeat (rr(5, 11)) @(posedge clk_slow);
      if (rr(0, 3) == 0) glitch;
      n = rr(1, 10);
      repeat (n) @(posedge clk_fast); #(DOFF);
      pulse_now;
    end
  endtask

  // reset applied while everything is idle (no pulse in flight): compared normally afterwards.
  // fe: fast edges to wait, dly: delay after that edge (fraction .13), hold: ns, fp: 1 = pulse at the first fast edge after release
  task idle_reset(input integer fe, input real dly, input real hold, input integer fp);
    begin
      repeat (fe) @(posedge clk_fast);
      #(dly);
      rst_n = 1'b0;
      #(hold);
      rst_n = 1'b1;
      if (fp != 0) begin #0.2; pulse_now; end
    end
  endtask

  // reset applied while a pulse is in flight (call right after pulse_now): e slow edges + dly after the sampling edge.
  // The state afterwards is not specified by the prompt, so comparison is suspended after release until flushed;
  // while rst_n is low data_out must be 0 and is compared.  dp != 0: data_in held high during the reset.
  task inflight_reset(input integer e, input real dly, input real hold, input integer dp);
    begin
      repeat (e) @(posedge clk_slow);
      #(dly);
      mask = 1'b1;
      rst_n = 1'b0;
      if (dp != 0) data_in = 1'b1;
      #(hold);
      rst_n = 1'b1;
      data_in = 1'b0;
      repeat (6) @(posedge clk_slow);
      mask = 1'b0;
    end
  endtask

  // ---------------- main stimulus ----------------
  integer i, j, k, e;
  initial begin
    st = 32'h1badf00d ^ (SEED * 32'h9e3779b1);
    rst_n = 1'b1; data_in = 1'b0;
    #1 rst_n = 1'b0;                    // asynchronous assertion at t = 1, before any clock edge
    chk_en = 1'b1;
    #(54.13 + 7.0 * IDX);               // reset held over several edges of both clocks
    rst_n = 1'b1;
    #0.2 pulse_now;                     // pulse at the very first clk_fast edge after reset release
    repeat (6) @(posedge clk_slow);

    // A: sampling edge at every position of the slow period, twice
    for (j = 0; j < 2; j = j + 1)
      for (k = 1; k <= 10; k = k + 1) begin
        to_pos(k);
        pulse_now;
        repeat (6) @(posedge clk_slow);
      end

    // B: sparse random pulses (with never-sampled glitches in between)
    for (i = 0; i < 70; i = i + 1) rand_pulse;
    repeat (6) @(posedge clk_slow);

    // C: reset while idle (flag parity varies), then pulses; some resets are glitches without any clock edge
    for (i = 0; i < 48; i = i + 1) begin
      for (j = 0; j < (i % 3); j = j + 1) rand_pulse;
      repeat (5) @(posedge clk_slow);
      idle_reset(rr(0, 12), rr(0, 9) + 0.13, hv(rr(0, 10)), i % 2);
      if (i % 4 != 1) rand_pulse;
    end
    repeat (6) @(posedge clk_slow);

    // D: reset while a pulse is in flight / data_out is high (comparison only while rst_n is low)
    for (e = 0; e < 4; e = e + 1)
      for (k = 0; k < 8; k = k + 1) begin
        repeat (5) @(posedge clk_slow);
        repeat (rr(1, 10)) @(posedge clk_fast); #(DOFF);
        pulse_now;
        inflight_reset(e, dlyv(k), hv(rr(0, 10)), (k + e) % 2);
        rand_pulse;
      end

    // E: random mixture
    for (i = 0; i < 60; i = i + 1) begin
      case (rr(0, 4))
        0, 1: rand_pulse;
        2: begin repeat (5) @(posedge clk_slow); idle_reset(rr(0, 12), rr(0, 9) + 0.13, hv(rr(0, 10)), rr(0, 1)); end
        3: begin
             repeat (5) @(posedge clk_slow);
             repeat (rr(1, 10)) @(posedge clk_fast); #(DOFF);
             pulse_now;
             inflight_reset(rr(0, 3), dlyv(rr(0, 7)), hv(rr(0, 10)), rr(0, 1));
           end
        default: begin rand_pulse; rand_pulse; end
      endcase
    end
    repeat (8) @(posedge clk_slow);
    done = 1'b1;
  end
endmodule

module tb;
  wire [31:0] e0, e1, e2, e3, e4, e5, e6, s0, s1, s2, s3, s4, s5, s6;
  wire        d0, d1, d2, d3, d4, d5, d6;

  //                  first fast edge, first slow edge (relative phase), data_in offset
  rfx_case #(.FO(20.0), .SO(21.0),  .DOFF(0.3), .SEED(1), .IDX(0)) c0 (.errors(e0), .samples(s0), .done(d0));
  rfx_case #(.FO(20.0), .SO(32.5),  .DOFF(2.7), .SEED(2), .IDX(1)) c1 (.errors(e1), .samples(s1), .done(d1));
  rfx_case #(.FO(20.0), .SO(43.0),  .DOFF(4.6), .SEED(3), .IDX(2)) c2 (.errors(e2), .samples(s2), .done(d2));
  rfx_case #(.FO(20.0), .SO(25.0),  .DOFF(8.1), .SEED(4), .IDX(3)) c3 (.errors(e3), .samples(s3), .done(d3));
  rfx_case #(.FO(20.0), .SO(77.0),  .DOFF(0.7), .SEED(5), .IDX(4)) c4 (.errors(e4), .samples(s4), .done(d4));
  rfx_case #(.FO(20.0), .SO(29.0),  .DOFF(6.7), .SEED(6), .IDX(5)) c5 (.errors(e5), .samples(s5), .done(d5));
  rfx_case #(.FO(20.0), .SO(30.5),  .DOFF(9.1), .SEED(7), .IDX(6)) c6 (.errors(e6), .samples(s6), .done(d6));

  wire [31:0] errors  = e0 + e1 + e2 + e3 + e4 + e5 + e6;
  wire [31:0] samples = s0 + s1 + s2 + s3 + s4 + s5 + s6;

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    wait (d0 && d1 && d2 && d3 && d4 && d5 && d6);
    #10 $finish;
  end
  initial begin #30000000; $display("TIMEOUT"); $finish; end   // watchdog only
endmodule
