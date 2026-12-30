`timescale 1ns/1ps
// Testbench for the 8.7x fractional divider (Prob017).
// clk_in period 10 (posedge at 5,15,..). rst (async, active low) changes at posedge+2; it always spans at
// least one rising edge. Output compared at posedge+1, +3, +9.
module tb;
  reg clk_in = 1'b0;
  always #5 clk_in = ~clk_in;

  reg rst;
  wire o_ref, o_dut;

  RefModule u_ref (.clk_in(clk_in), .rst(rst), .clk_out(o_ref));
  TopModule u_dut (.clk_in(clk_in), .rst(rst), .clk_out(o_dut));

  integer errors = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if (o_ref !== 1'bx && o_ref !== 1'bz && o_ref !== o_dut) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst=%b ref=%b dut=%b", $time, rst, o_ref, o_dut);
      end
    end
  endtask

  always @(posedge clk_in) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r);
    begin
      @(posedge clk_in); #2;
      rst = r;
    end
  endtask

  integer k, d, h;
  reg [31:0] seed = 32'h51F15EED;
  reg [31:0] rv;

  initial begin
    rst = 1'b1;
    #1 rst = 1'b0;
    cyc(0); cyc(0); cyc(0);
    cyc(1);
    repeat (600) cyc(1);                      // ~7 full 87-cycle super periods
    // reset applied after every number of cycles since release (covers every phase of the 87-cycle pattern)
    for (d = 0; d < 180; d = d + 1) begin
      repeat (d) cyc(1);
      repeat (1 + (d % 3)) cyc(0);
      cyc(1);
    end
    repeat (400) cyc(1);
    // random resets (some quite short, some long)
    for (k = 0; k < 4000; k = k + 1) begin
      rv = $random(seed);
      if (rv[7:0] < 8'd8) begin
        repeat (1 + (rv[9:8])) cyc(0);
        cyc(1);
      end else begin
        cyc(1);
      end
    end
    repeat (300) cyc(1);
    @(posedge clk_in); #30;
    $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
