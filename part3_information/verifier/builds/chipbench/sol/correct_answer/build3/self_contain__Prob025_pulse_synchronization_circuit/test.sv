`timescale 1ns/1ps
module tb;
  reg clk_fast=0;
  always #5 clk_fast=~clk_fast;
  reg clk_slow=0;
  always #50 clk_slow=~clk_slow;
  reg  rst_n;
  reg  data_in;
  wire  data_out_ref;
  wire  data_out_dut;
  RefModule good(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
  TopModule dut(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^data_out_ref !== 1'bx) && (data_out_ref !== data_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch data_out t=%0t ref=%h dut=%h",$time,data_out_ref,data_out_dut); end
    end
  endtask
  always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    data_in='0;
    repeat(3) @(negedge clk_fast);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk_fast);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      data_in=(i%110==7 || i%110==57);
      #2; check();
    end
    repeat(5) @(posedge clk_fast);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
