`timescale 1ns/1ps
// Testbench: 7:1 divider with 50% duty cycle. The output is itself a clock, so it is compared at 12 points
// of every 10 ns input period (including both sides of the falling edge of clk_in).
// Reset kind is not specified by the prompt: rst only changes at posedge+1, is held for >= 2 edges, and the
// samples between assertion and the next rising edge are skipped (works for sync and async implementations).
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg rst = 1'b0;
  wire o_r, o_d;

  RefModule ref0 (.clk_in(clk), .rst(rst), .clk_out7(o_r));
  TopModule dut0 (.clk_in(clk), .rst(rst), .clk_out7(o_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;
  reg     skip    = 1'b0;                     // 1 between a reset assertion and the next rising edge
  integer ncyc    = 0;                        // cycles since start (debug)

  real offs [0:11];
  initial begin
    offs[0] = 0.5;  offs[1] = 1.5;  offs[2] = 2.5;  offs[3] = 3.5;  offs[4] = 4.0;  offs[5] = 4.5;
    offs[6] = 5.5;  offs[7] = 6.5;  offs[8] = 7.5;  offs[9] = 8.5;  offs[10] = 9.0; offs[11] = 9.9;
  end

  task automatic check(input integer ph);
    begin
      if (chk_en && !skip) begin
        samples = samples + 1;
        if (o_r !== o_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d cyc=%0d rst=%b : ref clk_out7=%b dut clk_out7=%b", $time, ph, ncyc, rst, o_r, o_d);
        end
      end
    end
  endtask

  integer kk;
  real    tprev;
  always @(posedge clk) begin
    skip  = 1'b0;
    ncyc  = ncyc + 1;
    tprev = 0.0;
    for (kk = 0; kk < 12; kk = kk + 1) begin
      #(offs[kk] - tprev);
      tprev = offs[kk];
      check(kk);
    end
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------ stimulus (main thread sits at posedge+1)
  task automatic run(input integer n);        // let n rising edges pass
    begin repeat (n) @(posedge clk); #1; end
  endtask
  task automatic do_reset(input integer hold); // assert reset now, hold over `hold` rising edges (>= 2), release at posedge+1
    begin
      rst  = 1'b0;
      skip = 1'b1;
      repeat (hold) @(posedge clk);
      #1;
      rst  = 1'b1;
    end
  endtask

  integer i, j, n, h;
  initial begin
    // power-on reset (low from time 0)
    repeat (3) @(posedge clk); #1;
    chk_en = 1'b1;
    run(2);
    rst = 1'b1;
    run(30);                                   // four full periods after reset release

    // reset after N cycles (all phases of the mod-7 counter, both output levels), several hold lengths
    for (n = 1; n <= 45; n = n + 1) begin
      do_reset(2 + (n % 4));
      run(n);
    end
    run(20);
    for (n = 45; n >= 1; n = n - 1) begin
      do_reset(2);
      run(n);
      do_reset(3);
      run(n + 7);
    end
    run(30);

    // random resets at random times, random hold lengths
    for (i = 0; i < 400; i = i + 1) begin
      do_reset(2 + ($urandom % 6));
      run(1 + ($urandom % 40));
    end
    for (i = 0; i < 200; i = i + 1) begin
      do_reset(2);
      run(1 + ($urandom % 9));
    end
    // long reset
    do_reset(40);
    run(25);

    // long free run: many 7-cycle periods
    run(4000);
    // another reset in the middle of long operation, then long run again
    do_reset(2);
    run(2500);
    do_reset(5);
    run(21);
    do_reset(2);
    run(5);
    do_reset(2);
    run(2);
    do_reset(2);
    run(3);
    do_reset(2);
    run(1000);
    $finish;
  end

  initial begin
    #20000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
