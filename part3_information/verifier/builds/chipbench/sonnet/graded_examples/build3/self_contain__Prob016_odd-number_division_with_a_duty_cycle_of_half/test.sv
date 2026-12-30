`timescale 1ns/1ps
// Testbench for the 7:1 / 50% duty-cycle clock divider (Prob016).
// clk_in period 10 (posedge at 5,15,..; negedge at 10,20,..). rst changes at posedge+2.
// Reset is only said to be "active low" (not specified whether asynchronous), so after every assertion of rst
// the comparison is suppressed until a falling edge and then a rising clk_in edge have both seen rst low; from
// then on the output must equal the reference (both async and sync-reset implementations agree from there).
module tb;
  reg clk_in = 1'b0;
  always #5 clk_in = ~clk_in;

  reg rst;
  wire o_ref, o_dut;

  RefModule u_ref (.clk_in(clk_in), .rst(rst), .clk_out7(o_ref));
  TopModule u_dut (.clk_in(clk_in), .rst(rst), .clk_out7(o_dut));

  integer errors = 0;
  integer samples = 0;
  reg armed = 1'b0;
  reg neg_seen = 1'b0;

  task automatic check;
    begin
      if (armed) begin
        samples = samples + 1;
        if (o_ref !== 1'bx && o_ref !== 1'bz && o_ref !== o_dut) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t rst=%b ref=%b dut=%b", $time, rst, o_ref, o_dut);
        end
      end
    end
  endtask

  always @(negedge clk_in) if (rst === 1'b0) neg_seen = 1'b1;

  // sampling points inside every clock period (clk_in has posedge at 5+10k, negedge at 10+10k)
  always @(posedge clk_in) begin
    if (rst === 1'b0 && neg_seen) armed = 1'b1;
    #0.5 check;
    #0.5 check;   // +1.0
    #2   check;   // +3.0
    #1.5 check;   // +4.5
    #1   check;   // +5.5
    #1.5 check;   // +7.0
    #2   check;   // +9.0
    #0.5 check;   // +9.5
  end

  task automatic cyc(input r);
    begin
      @(posedge clk_in); #2;
      if (r === 1'b0 && rst !== 1'b0) begin armed = 1'b0; neg_seen = 1'b0; end   // new reset assertion: suppress compare until edges saw it
      rst = r;
    end
  endtask

  integer k, d, h;
  reg [31:0] seed = 32'h7C0FFEE7;
  reg [31:0] rv;

  initial begin
    rst = 1'b1;
    #1 rst = 1'b0;
    cyc(0); cyc(0); cyc(0);
    cyc(1);
    repeat (60) cyc(1);                       // free run
    // reset applied after every possible number of cycles since release, held 1..3 edges
    for (d = 0; d < 30; d = d + 1) begin
      for (h = 1; h <= 3; h = h + 1) begin
        repeat (d) cyc(1);
        repeat (h) cyc(0);
        cyc(1);
      end
    end
    repeat (200) cyc(1);
    // random resets
    for (k = 0; k < 4000; k = k + 1) begin
      rv = $random(seed);
      if (rv[7:0] < 8'd6) begin
        repeat (1 + (rv[9:8])) cyc(0);
        cyc(1);
      end else begin
        cyc(1);
      end
    end
    repeat (100) cyc(1);
    @(posedge clk_in); #30;
    $finish;
  end

  initial begin #5_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
