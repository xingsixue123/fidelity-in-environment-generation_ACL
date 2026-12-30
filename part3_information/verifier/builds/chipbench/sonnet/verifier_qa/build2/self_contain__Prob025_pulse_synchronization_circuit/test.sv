`timescale 1ns/1ps
module tb;
  // fast clock: period 10 ns, posedges at 5,15,...
  reg clk_fast = 0;
  initial forever #5 clk_fast = ~clk_fast;
  // slow clock: period 100 ns, rising edges at 53.7, 153.7, ... (never coincident with a fast edge;
  // every slow rising edge is 3.7 ns after a fast rising edge and 1.3 ns before the next one)
  reg clk_slow = 0;
  initial begin #3.7; forever #50 clk_slow = ~clk_slow; end

  reg rst_n, data_in;
  wire o_ref, o_dut;

  RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(o_ref));
  TopModule dut_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(o_dut));

  // reference X (and only reference X) is "don't care" per bit
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every fast clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, o_ref}, {255'b0, o_dut})) errors = errors + 1;
      #5;
    end
  end
  // and 1 ns before every slow clock edge (t = 52.7, 102.7, ...)
  initial begin
    #52.7;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, o_ref}, {255'b0, o_dut})) errors = errors + 1;
      #50;
    end
  end

  // Single-cycle data_in pulse applied 2 ns after a fast posedge.  Fast posedges are at 5+10j, slow posedges S at
  // 53.7+100k, so S is 1.3 ns before a fast edge and 8.7 ns after the previous one.  The pulse is sampled by the fast edge
  // at S + 11.3 + 10*m ns (m = 0..9, i.e. every one of the 10 fast edges of a slow period is used as sampling edge).
  // Returns 2 ns after the sampling edge.
  task automatic pulse_at(input integer m);
    begin
      @(posedge clk_slow);
      repeat (m + 1) @(posedge clk_fast);
      #2 data_in = 1'b1;
      @(posedge clk_fast);
      #2 data_in = 1'b0;
    end
  endtask

  task automatic slow_edges(input integer n);
    begin repeat (n) @(posedge clk_slow); end
  endtask

  integer i, m, k;
  initial begin
    rst_n <= 1'b0;  data_in <= 1'b0;        // asynchronous reset asserted from t = 0
    @(posedge clk_fast); #2;
    slow_edges(1);
    @(posedge clk_fast); #2 data_in = 1'b1; // a pulse while reset is low: must have no effect
    @(posedge clk_fast); #2 data_in = 1'b0;
    slow_edges(2);
    @(posedge clk_fast); #2.5 rst_n = 1'b1; // release between edges
    slow_edges(3);                          // idle after reset

    // sweep the pulse position inside the slow period (10 positions), >= 6 slow cycles apart
    for (m = 0; m < 10; m = m + 1) begin
      pulse_at(m);
      slow_edges(6);
    end
    for (m = 9; m >= 0; m = m - 1) begin
      pulse_at(m);
      slow_edges(7);
    end

    // reset while data_out is high (flag = 1 and the pulse is being output), held ~1.7 slow cycles
    pulse_at(4);                            // flag toggles (flag state depends on the history)
    slow_edges(2);                          // data_out has just gone high
    #20 rst_n = 1'b0;
    #170 rst_n = 1'b1;
    slow_edges(4);
    pulse_at(7);                            // normal operation after the reset
    slow_edges(6);

    // reset with a toggle in flight (flag changed, synchroniser has not seen it yet)
    pulse_at(1);
    #1.5 rst_n = 1'b0;
    #120 rst_n = 1'b1;
    slow_edges(5);
    pulse_at(3);
    slow_edges(6);

    // reset in the idle period with flag = 1 (odd number of pulses since the last reset)
    #33 rst_n = 1'b0;
    #230 rst_n = 1'b1;
    slow_edges(4);
    pulse_at(5);
    slow_edges(6);
    pulse_at(5);                            // flag back to 0
    slow_edges(6);
    #47.3 rst_n = 1'b0;                     // reset in the idle period with flag = 0
    #115 rst_n = 1'b1;
    slow_edges(3);

    // short reset glitches (no clock edge inside) while data_out = 1 and flag = 1
    pulse_at(2);
    slow_edges(2);
    #22.4 rst_n = 1'b0;                     // between fast edges
    #1.0 rst_n = 1'b1;
    slow_edges(4);
    pulse_at(6);
    slow_edges(2);
    #12.2 rst_n = 1'b0;
    #1.6 rst_n = 1'b1;
    slow_edges(5);
    pulse_at(8);
    slow_edges(6);

    // random pulse phases, random spacing (6..9 slow cycles), occasional reset in between
    for (i = 0; i < 60; i = i + 1) begin
      m = $urandom_range(0, 9);
      pulse_at(m);
      k = $urandom_range(6, 9);
      slow_edges(k);
      if ($urandom_range(0, 9) == 0) begin
        #($urandom_range(5, 90) + 0.6) rst_n = 1'b0;
        #($urandom_range(2, 160) + 0.2) rst_n = 1'b1;
        slow_edges(3);
      end
    end
    slow_edges(6);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
