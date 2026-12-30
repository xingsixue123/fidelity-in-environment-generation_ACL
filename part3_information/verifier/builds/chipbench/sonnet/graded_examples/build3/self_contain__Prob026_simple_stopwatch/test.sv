`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg rst_n = 1'b1;
  wire [5:0] second_ref, minute_ref, second_dut, minute_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [11:0] r, input [11:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 12; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({second_ref, minute_ref}, {second_dut, minute_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b ref=%0d:%0d dut=%0d:%0d", $time, rst_n,
                   minute_ref, second_ref, minute_dut, second_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // one cycle: wait for the edge, change reset at +2
  task automatic cyc(input r);
    begin
      @(posedge clk); #2;
      rst_n = r;
    end
  endtask
  // asynchronous glitch of the reset that never covers a clock edge
  task automatic glitch;
    begin
      @(posedge clk); #2;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  // reset asserted in mid-cycle (+6) and held for n edges, released at +2
  task automatic late_reset(input integer n);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0;
      for (j = 0; j < n; j = j + 1) cyc(0);
      cyc(1);
    end
  endtask
  task automatic reset_n(input integer n);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(0);
      cyc(1);
    end
  endtask
  // run (bounded) until the reference shows minute m, second s (state visible right after an edge)
  task automatic run_to(input integer m, input integer s);
    integer j;
    begin
      j = 0;
      while (!(minute_ref === m && second_ref === s) && j < 4000) begin cyc(1); j = j + 1; end
    end
  endtask

  integer k, n;
  reg [31:0] seed = 32'hC0FFEE11;
  initial begin
    #1 rst_n = 1'b0;                 // initial reset (negedge at t=1)
    cyc(0); cyc(0);
    cyc(1);
    // first normal run: 60 s per minute, then minute 60 pause (reached after 3601 edges)
    repeat (3700) cyc(1);
    repeat (130) cyc(1);             // stays paused
    // reset while paused, then it must start again
    cyc(0); cyc(1);
    repeat (200) cyc(1);
    glitch; repeat (5) cyc(1);
    // reset at specific points
    run_to(0, 60); cyc(0); cyc(1); repeat (5) cyc(1);          // reset on second==60
    run_to(1, 59); cyc(0); cyc(0); cyc(1); repeat (5) cyc(1);
    run_to(2, 1);  glitch; repeat (70) cyc(1);
    run_to(3, 60); late_reset(1); repeat (3) cyc(1);
    run_to(4, 30); reset_n(2); repeat (3) cyc(1);
    // second run to the end: reset right before minute becomes 60 and right after
    for (k = 0; k < 60; k = k + 1) begin
      // fast-forward by letting time pass (no resets)
      repeat (60) cyc(1);
    end
    repeat (20) cyc(1);
    // reset one edge before minute reaches 60 (minute 59, second 60) : state must clear
    cyc(0); cyc(1);
    run_to(59, 59);  cyc(1); cyc(1); cyc(0); cyc(1);
    repeat (100) cyc(1);
    run_to(59, 60);  cyc(0); cyc(1); repeat (4) cyc(1);
    run_to(59, 60);  cyc(1); cyc(1); repeat (3) cyc(1);       // 60:1 -> pause
    glitch; repeat (3) cyc(1);
    // random phase: occasional resets (sync-length, glitches, late)
    for (k = 0; k < 6000; k = k + 1) begin
      n = $random(seed) & 255;
      if (n == 0)       cyc(0);
      else if (n == 1)  glitch;
      else if (n == 2)  late_reset(1 + ($random(seed) & 3));
      else if (n == 3)  begin cyc(0); cyc(0); cyc(0); end
      else              cyc(1);
      // release the reset if it is asserted
      if (rst_n === 1'b0) cyc(1);
    end
    // short bursts of reset pulses at random phases of second counting
    for (k = 0; k < 300; k = k + 1) begin
      n = $random(seed) & 127;
      repeat (n) cyc(1);
      case (k % 3)
        0: begin cyc(0); cyc(1); end
        1: glitch;
        2: late_reset(1);
      endcase
    end
    repeat (130) cyc(1);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
