`timescale 1ns/1ps
// Testbench for the 4-bit Gray code counter (Prob023).
// Clock period 10 (posedge at 5,15,..). rst_n (async, active low) changes at posedge+2 (or pulses low strictly
// between edges). gray_out compared at posedge+1, +3, +9.
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg rst_n;
  wire [3:0] g_ref, g_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .gray_out(g_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .gray_out(g_dut));

  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [3:0] r, input [3:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 4; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(g_ref, g_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b ref=%b dut=%b", $time, rst_n, g_ref, g_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r);
    begin
      @(posedge clk); #2;
      rst_n = r;
    end
  endtask
  // rst_n pulses low strictly between two clock edges (async clear without any edge seen in reset)
  task automatic glitch;
    begin
      @(posedge clk); #2;
      rst_n = 1;
      #0.5 rst_n = 0;     // +2.5
      #3.5 rst_n = 1;     // +6
    end
  endtask

  integer k, d, h;
  reg [31:0] seed = 32'h6A7C0DE5;
  reg [31:0] rv;

  initial begin
    rst_n = 1'b1;
    #1 rst_n = 1'b0;
    cyc(0); cyc(0); cyc(0);
    cyc(1);
    repeat (150) cyc(1);                      // ~4.5 full laps (32 cycles each)
    // reset after every number of cycles since the previous release (every count and phase), held 1..3 edges
    for (d = 0; d < 80; d = d + 1) begin
      repeat (d) cyc(1);
      repeat (1 + (d % 3)) cyc(0);
      cyc(1);
    end
    // the same with a pulse that never spans a clock edge
    for (d = 0; d < 40; d = d + 1) begin
      repeat (d) cyc(1);
      glitch;
      repeat (6) cyc(1);
    end
    // reset, then confirm the first two cycles precisely (0000, 0001)
    cyc(0); cyc(1); cyc(1); cyc(1); cyc(1); cyc(1);
    repeat (70) cyc(1);
    // random resets
    for (k = 0; k < 4000; k = k + 1) begin
      rv = $random(seed);
      if (rv[7:0] < 8'd5) begin
        repeat (1 + rv[9:8]) cyc(0);
        cyc(1);
      end else if (rv[7:0] < 8'd8) begin
        glitch;
      end else begin
        cyc(1);
      end
    end
    repeat (100) cyc(1);
    @(posedge clk); #30;
    $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
