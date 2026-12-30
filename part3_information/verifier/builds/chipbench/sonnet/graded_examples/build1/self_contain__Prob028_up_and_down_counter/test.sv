`timescale 1ns/1ps
`default_nettype wire
module tb;
  // ---- clock: period 10 ns, posedge at t=5,15,25,... ----
  reg clk = 0;
  always #5 clk = ~clk;

  // ---- DUT inputs (driven by stimulus only) ----
  reg rst_n;
  reg mode;
  wire [3:0] number_ref, number_dut;
  wire       zero_ref, zero_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

  // X/Z bits of the REF are don't-care, X/Z in the DUT where ref is known = mismatch
  function automatic bit mism(input [63:0] r, input [63:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;            // ref fully known and different
      else
        for (int i = 0; i < 64; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({number_ref, zero_ref}, {number_dut, zero_dut})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b mode=%b number ref=%0d dut=%0d zero ref=%b dut=%b",
                   $time, rst_n, mode, number_ref, number_dut, zero_ref, zero_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9. Inputs change only at +2 / +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---- stimulus ----
  // One clock cycle. Call n sets the inputs seen by the NEXT posedge.
  //   rn: rst_n value seen by that edge; m: mode value seen by that edge.
  //   rt: when rst_n changes: 0 -> at posedge+2, 1 -> at +4, 2 -> at +7, 3 -> a low pulse from +2 to +7 (no clock edge inside reset)
  //   late: mode shows a random garbage value from +2 until +7 and takes its real value only at +7
  task automatic cyc(input rn, input m, input integer rt, input late);
    begin
      @(posedge clk); #2;
      mode = late ? $urandom : m;
      if (rt == 0) rst_n = rn;
      if (rt == 3) rst_n = 0;
      #2;
      if (rt == 1) rst_n = rn;
      #3;
      mode = m;
      if (rt == 2) rst_n = rn;
      if (rt == 3) rst_n = 1;
    end
  endtask

  task automatic run(input integer n, input m);
    for (int k = 0; k < n; k++) cyc(1, m, 0, $urandom);
  endtask

  // reset event: len>=1 clock edges with rst_n low (or a no-edge pulse when len==0); assertion time class rt
  task automatic do_reset(input integer len, input integer rt);
    begin
      if (len == 0) cyc(1, $urandom, 3, 0);
      else for (int j = 0; j < len; j++) cyc(0, $urandom, (j == 0) ? rt : 0, $urandom);
    end
  endtask

  // random phase: p1000 = probability (per mille) that mode=1, prst = reset probability per mille
  task automatic rnd(input integer n, input integer p1000, input integer prst);
    integer k;
    begin
      for (k = 0; k < n; k++) begin
        if (($urandom % 1000) < prst) do_reset($urandom % 4, $urandom % 3);
        cyc(1, (($urandom % 1000) < p1000), $urandom % 3, $urandom);
      end
    end
  endtask

  integer v, m, base;
  initial begin
    rst_n = 1; mode = 0;
    do_reset(3, 0);
    chk_en = 1;
    run(1, 1);
    // plain counting: two full wraps up, then down, then up again
    run(25, 1);
    run(25, 0);
    run(23, 1);
    // toggling every cycle (oscillates around 0/1, zero flag toggles)
    for (int k = 0; k < 30; k++) cyc(1, k[0], 0, 0);
    for (int k = 0; k < 30; k++) cyc(1, ~k[0], 0, 0);
    // toggle every 2 cycles, every 3 cycles
    for (int k = 0; k < 60; k++) cyc(1, (k/2) % 2, 0, $urandom);
    for (int k = 0; k < 90; k++) cyc(1, (k/3) % 2, 0, $urandom);
    // wrap points with mode flips right at 9 and 0
    for (int k = 0; k < 4; k++) begin
      do_reset(1, 0);
      run(9, 1);               // number = 9
      cyc(1, 1, 0, 0);         // 9 -> 0
      cyc(1, 0, 0, 0);         // 0 -> 9
      cyc(1, 0, 0, 0);         // 9 -> 8
      cyc(1, 1, 0, 0);
      cyc(1, 1, 0, 0);
      run(5 + k, k[0]);
    end
    // reset while number holds each value (up counting and down counting), all assertion times
    for (v = 0; v < 10; v++) begin
      for (m = 0; m < 2; m++) begin
        do_reset(1 + (v % 3), (v + m) % 3);
        if (m == 1) run(v, 1); else run((10 - v) % 10, 0);
        // reset hits while number == v; keep running a few cycles in both directions afterwards
        do_reset(1 + ((v + m) % 2), (v + 2 * m) % 3);
        run(4, m[0]);
        run(12, ~m[0]);
      end
    end
    // reset pulses without a clock edge while number != 0
    for (v = 1; v < 10; v++) begin
      do_reset(1, 0);
      run(v, 1);
      do_reset(0, 0);
      run(3, 1);
      run(2, 0);
    end
    // random phases with different mode biases and reset rates
    rnd(1500, 500, 0);
    rnd(1500, 500, 25);
    rnd(1200, 950, 8);
    rnd(1200, 50, 8);
    rnd(800, 800, 60);
    rnd(800, 200, 60);
    rnd(1500, 500, 100);
    rnd(1500, 990, 3);
    rnd(1500, 10, 3);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
