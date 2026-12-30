`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n;
  wire [5:0] sec_ref, sec_dut, min_ref, min_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .second(sec_ref), .minute(min_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .second(sec_dut), .minute(min_dut));

  function automatic bit mism(input [11:0] r, input [11:0] d);
    mism = 0;
    for (int i = 0; i < 12; i++)
      if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({sec_ref, min_ref}, {sec_dut, min_dut})) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b second ref=%0d dut=%0d  minute ref=%0d dut=%0d", $time, rst_n, sec_ref, sec_dut, min_ref, min_dut);
      end
    end
  endtask
  // sample 4x per cycle, away from edges / input changes (inputs change at +2 and +7): posedge+1,+3,+6,+9
  always @(posedge clk) begin
    #1 compare; #2 compare; #3 compare; #3 compare;
  end

  // one cycle: rst_n = r1 at posedge+2, rst_n = r2 at posedge+7
  task automatic step2(input r1, input r2);
    begin
      @(posedge clk); #2;
      rst_n = r1;
      #5;
      rst_n = r2;
    end
  endtask
  task automatic step(input r);
    step2(r, r);
  endtask

  // reset events (inputs change only at posedge+2 / +7)
  //  kind 0: low from +7, stays low over exactly one clock edge, released at +7 of the next cycle
  //  kind 1: glitch low +2 .. +7 inside one cycle (no clock edge inside; only an async reset can react)
  //  kind 2: low from +7 until +2 of the next cycle (one clock edge inside)
  //  kind 3: low from +2 for n+1 clock edges
  //  kind 4: low from +7, then n further low cycles
  task automatic rst_event(input integer kind, input integer n);
    begin
      case (kind)
        0: begin step2(1, 0); step2(0, 1); end
        1: step2(0, 1);
        2: begin step2(1, 0); step2(1, 1); end
        3: begin step(0); repeat (n) step(0); end
        default: begin step2(1, 0); repeat (n) step(0); end
      endcase
    end
  endtask

  integer k, i, nn, kk;
  integer klist [0:19];
  initial begin
    klist[0] = 0;    klist[1] = 1;    klist[2] = 2;    klist[3] = 3;    klist[4] = 58;   klist[5] = 59;
    klist[6] = 60;   klist[7] = 61;   klist[8] = 62;   klist[9] = 119;  klist[10] = 120; klist[11] = 121;
    klist[12] = 122; klist[13] = 180; klist[14] = 181; klist[15] = 1800; klist[16] = 3540; klist[17] = 3599;
    klist[18] = 3600; klist[19] = 3601;

    rst_n = 0;
    step(0); step(0); step(0);
    chk_en = 1;
    step(0);

    // --- full run from reset until paused at minute = 60 (3601 edges), stay paused for a while
    repeat (3601 + 400) step(1);
    // reset while paused, then run all the way again
    rst_event(3, 1);
    repeat (3601 + 150) step(1);
    rst_event(1, 0);                       // glitch reset (no clock edge) while paused
    repeat (130) step(1);

    // --- reset after k cycles of counting, with every kind of reset event
    for (i = 0; i < 20; i++) begin
      kk = klist[i];
      rst_event(3, i % 3);
      repeat (kk) step(1);
      rst_event(i % 5, 1 + (i % 4));
      repeat (70 + (i % 7)) step(1);
    end
    // all kinds at several positions inside the first two minutes
    for (k = 55; k < 70; k++) begin
      for (i = 0; i < 5; i++) begin
        rst_event(3, 1);
        repeat (k) step(1);
        rst_event(i, 1 + (k % 3));
        repeat (4) step(1);
      end
    end
    for (k = 118; k < 126; k++) begin
      for (i = 0; i < 5; i++) begin
        rst_event(3, 1);
        repeat (k) step(1);
        rst_event(i, 1 + (k % 3));
        repeat (4) step(1);
      end
    end

    // --- constrained random resets (percent chance per cycle)
    for (i = 0; i < 6; i++) begin
      nn = (i < 2) ? 1 : (i < 4) ? 5 : 15;
      repeat (2500) begin
        if (($urandom % 1000) < nn * 10) rst_event($urandom % 5, $urandom % 4);
        else step(1);
      end
      repeat (100) step(1);
    end
    // rare resets, long runs
    repeat (3700) step(1);
    rst_event(2, 0);
    repeat (3700) step(1);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end
endmodule
