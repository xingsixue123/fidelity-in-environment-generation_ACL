`timescale 1ns/1ps
module tb;
  reg clk_in=0;
  always #5 clk_in=~clk_in;
  reg  rst;
  wire  clk_out_ref;
  wire  clk_out_dut;
  RefModule good(.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
  TopModule dut(.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^clk_out_ref !== 1'bx) && (clk_out_ref !== clk_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch clk_out t=%0t ref=%h dut=%h",$time,clk_out_ref,clk_out_dut); end
    end
  endtask
  always @(posedge clk_in or negedge clk_in) begin #1; check(); end
  integer i;
  initial begin
    rst=1'b0;
    repeat(3) @(negedge clk_in);
    #1; check();
    rst=1'b1;
    #1; check();
    for(i=0;i<940;i=i+1) begin
      @(negedge clk_in);
      rst=(i==205 || i==206) ? 1'b0 : 1'b1;
      #2; check();
    end
    repeat(5) @(posedge clk_in);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
