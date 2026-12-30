`timescale 1ns/1ps
// Testbench for the 001011 cyclic sequence generator (registered output, async active-low reset).
// Clock period 10 (posedge at 5,15,..). rst_n changes at posedge+2 (or at other offsets for the pulse tests);
// outputs compared at +1, +3 and +9 of every cycle.
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n;
  wire data_ref, data_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data(data_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data(data_dut));

  integer errors  = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if (data_ref !== 1'bx && data_ref !== data_dut) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data ref=%b dut=%b", $time, rst_n, data_ref, data_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  reg [31:0] seed = 32'h0014_5eed;
  function automatic integer rndn(input integer n);   // 0..n-1
    reg [31:0] t;
    begin
      t = $random(seed);
      rndn = t[30:0] % n;
    end
  endfunction

  // one clock cycle: wait for the edge, then set rst_n at +2
  task automatic step(input r);
    begin @(posedge clk); #2; rst_n = r; end
  endtask

  // asynchronous reset pulse inside a cycle, no clock edge in it (+2 .. +6)
  task automatic glitch;
    begin @(posedge clk); #2; rst_n = 1'b0; #4; rst_n = 1'b1; end
  endtask

  // reset asserted at +off_a of a cycle and released len ns later (may span clock edges)
  task automatic rpulse(input integer off_a, input integer len);
    begin
      @(posedge clk); #(off_a); rst_n = 1'b0; #(len); rst_n = 1'b1;
    end
  endtask

  task automatic run(input integer n);
    begin repeat (n) step(1'b1); end
  endtask

  integer i, k, h;
  initial begin
    rst_n = 1'b0;
    step(0); step(0); step(0);
    run(40);                               // several periods after the first reset
    // held reset applied after k cycles of free running (every phase of the sequence, twice around)
    for (k = 0; k < 14; k = k + 1) begin
      run(k);
      repeat (1 + (k % 3)) step(1'b0);
      run(15);
    end
    // asynchronous pulse (no clock edge inside) after k cycles
    for (k = 0; k < 14; k = k + 1) begin
      run(k);
      glitch;
      run(15);
    end
    // pulses at other offsets, one that spans clock edges
    for (k = 0; k < 12; k = k + 1) begin
      run(k + 1);
      rpulse(3, 3);
      run(14);
      rpulse(7, 2);
      run(k);
      rpulse(1, 12);
      run(14);
      rpulse(4, 17);
      run(14);
      rpulse(8, 4);
      run(14);
    end
    // reset asserted for many cycles: data must stay 0
    repeat (8) step(1'b0);
    run(20);
    // random operation with random resets (held and glitches)
    for (i = 0; i < 6000; i = i + 1) begin
      k = rndn(100);
      if (k < 2)      begin h = 1 + rndn(3); repeat (h) step(1'b0); end
      else if (k < 4) glitch;
      else if (k < 5) rpulse(1 + rndn(8), 1 + rndn(15));
      else            step(1'b1);
    end
    run(30);
    // long uninterrupted run (several hundred periods)
    run(1500);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
