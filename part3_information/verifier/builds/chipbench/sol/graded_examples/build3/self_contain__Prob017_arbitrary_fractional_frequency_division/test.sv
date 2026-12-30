`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk_in;
  reg  rst;
  wire  ref_clk_out, dut_clk_out;
  RefModule ref_inst (.clk_in(clk_in), .rst(rst), .clk_out(ref_clk_out));
  TopModule dut_inst (.clk_in(clk_in), .rst(rst), .clk_out(dut_clk_out));
  initial begin clk_in=0; forever #5 clk_in=~clk_in; end
  task check;
    begin
      samples=samples+1;
      if ({ref_clk_out} !== {dut_clk_out}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=0;
  initial begin
    #2;
    repeat (3) @(negedge clk_in);
    #1; check;
    rst=1;
    #1; check;
    repeat (800) begin
      @(negedge clk_in);
      #1; check;
      @(posedge clk_in); #2; check;
    end
    @(negedge clk_in); rst=0; #1; check;
    repeat (2) begin @(posedge clk_in); #2; check; end
    @(negedge clk_in); rst=1; #1; check;
    repeat (24) begin @(posedge clk_in); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
