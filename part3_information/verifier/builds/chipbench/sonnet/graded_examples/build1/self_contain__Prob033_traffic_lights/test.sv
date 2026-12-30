`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg        pass_request;
  wire [7:0] clock_ref, clock_dut;
  wire       red_ref, red_dut, yellow_ref, yellow_dut, green_ref, green_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                   .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                   .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

  function automatic bit mism(input [63:0] r, input [63:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;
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
      if (mism({clock_ref, red_ref, yellow_ref, green_ref}, {clock_dut, red_dut, yellow_dut, green_dut})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b pass=%b clock ref=%0d dut=%0d  rgy ref=%b%b%b dut=%b%b%b",
                   $time, rst_n, pass_request, clock_ref, clock_dut, red_ref, green_ref, yellow_ref, red_dut, green_dut, yellow_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9. Inputs change only at +2 / +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // One clock cycle: sets the inputs seen by the NEXT posedge.
  //   rt: when rst_n changes: 0 -> posedge+2, 1 -> +4, 2 -> +7, 3 -> low pulse from +2 to +7 (async reset, no clock edge inside)
  //   late: pass_request shows a random garbage value from +2 until +7 and takes its real value only at +7
  task automatic cyc(input rn, input p, input integer rt, input late);
    begin
      @(posedge clk); #2;
      pass_request = late ? $urandom : p;
      if (rt == 0) rst_n = rn;
      if (rt == 3) rst_n = 0;
      #2;
      if (rt == 1) rst_n = rn;
      #3;
      pass_request = p;
      if (rt == 2) rst_n = rn;
      if (rt == 3) rst_n = 1;
    end
  endtask

  // normal cycle (no reset event)
  task automatic go(input p);
    cyc(1, p, $urandom % 3, $urandom);
  endtask

  task automatic goN(input integer n, input p);
    for (int k = 0; k < n; k++) go(p);
  endtask

  // len>=1: len clock edges with rst_n low; len==0: async pulse with no clock edge inside reset
  task automatic do_reset(input integer len, input integer rt);
    begin
      if (len == 0) cyc(1, $urandom, 3, 0);
      else for (int j = 0; j < len; j++) cyc(0, $urandom, (j == 0) ? rt : 0, $urandom);
    end
  endtask

  // wait (pass_request=0) until the REF shows the given light with the given clock value (guard against loops); the
  // next edge will be the one that sees this state
  // which: 0 red, 1 green, 2 yellow
  task automatic wait_for(input integer which, input integer cv);
    integer guard;
    begin
      guard = 0;
      while (!((which == 0 ? red_ref : which == 1 ? green_ref : yellow_ref) === 1'b1 && clock_ref === cv) && guard < 400) begin
        go(0);
        guard++;
      end
    end
  endtask

  // random phase: ppass per mille, prst per mille. Pass is sometimes held for a few cycles
  task automatic rnd(input integer n, input integer ppass, input integer hold, input integer prst);
    integer k, h;
    begin
      h = 0;
      for (k = 0; k < n; k++) begin
        if (($urandom % 1000) < prst) begin do_reset($urandom % 4, $urandom % 3); h = 0; end
        if (h == 0 && ($urandom % 1000) < ppass) h = 1 + ($urandom % hold);
        go(h > 0);
        if (h > 0) h--;
      end
    end
  endtask

  integer k, v;
  initial begin
    rst_n = 1; pass_request = 0;
    do_reset(3, 0);
    chk_en = 1;
    // power-up sequence and 4 full light cycles without pedestrian
    goN(3 + 75 * 4 + 7, 0);
    // pass_request held through everything for 3 cycles of the lights (including the start-up sequence)
    do_reset(2, 1);
    goN(3 + 75 * 3, 1);
    // pass_request at each possible clock value of the green light (single cycle pulse), clock = 60 ... 1
    for (k = 60; k >= 1; k--) begin
      do_reset(1 + (k % 3), k % 3);
      wait_for(1, k);
      go(1);
      goN(((k > 10) ? 22 : 14 + (k % 10)), 0);
    end
    // 2-cycle pulses at some values, and pulse that starts one cycle earlier (last red cycle / first green cycle)
    for (k = 62; k >= 8; k -= 3) begin
      do_reset(1, 0);
      wait_for(1, (k > 60) ? 60 : k);
      go(1); go(1);
      goN(20, 0);
    end
    // pass_request in red and yellow at every clock value (must have no effect), single cycle
    for (k = 10; k >= 1; k--) begin
      do_reset(1, k % 3);
      wait_for(0, k);
      go(1); goN(2, 0);
      goN(75, 0);
    end
    for (k = 5; k >= 1; k--) begin
      do_reset(1, k % 3);
      wait_for(2, k);
      go(1); goN(2, 0);
      goN(20, 0);
    end
    // pass_request pulse during red, then green, in the same lights period: pass at the last red cycle and the first green cycle
    do_reset(1, 0);
    wait_for(0, 1); go(1); go(1); go(1);
    goN(30, 0);
    // pass_request while the start-up sequence runs, each position
    for (k = 0; k < 4; k++) begin
      do_reset(1, 0);
      goN(k, 0); go(1); goN(8, 0);
    end
    // reset in every phase, every length / assertion time / pulse
    for (k = 0; k < 90; k++) begin
      do_reset(1, 0);
      goN(k, 0);
      do_reset(1 + (k % 3), k % 3);
      goN(8 + (k % 7), k % 2);
    end
    for (k = 0; k < 40; k++) begin
      do_reset(1, 0);
      goN(k * 2, 0);
      do_reset(0, 0);
      goN(6, 0);
    end
    // the longest idle run (without reset), with an occasional pass request in the green half
    goN(300, 0);
    // random phases
    rnd(3000, 10, 3, 0);
    rnd(3000, 40, 2, 0);
    rnd(3000, 150, 4, 0);
    rnd(3000, 15, 3, 8);
    rnd(3000, 30, 5, 25);
    rnd(2000, 500, 8, 3);
    rnd(6000, 8, 1, 2);
    goN(100, 0);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
