`timescale 1ps/1ps
module tb;
  reg clk_fast=0,clk_slow=0,rst_n,data_in; logic out_ref,out_dut;
  integer errors=0,samples=0,i;
  always #1 clk_fast=~clk_fast; always #10 clk_slow=~clk_slow;
  RefModule u_ref(.clk_fast,.clk_slow,.rst_n,.data_in,.data_out(out_ref));
  TopModule dut(.clk_fast,.clk_slow,.rst_n,.data_in,.data_out(out_dut));
  always @(posedge clk_slow) begin #1; samples++; if(out_dut!==out_ref) errors++; end
  always @(posedge clk_fast) begin #1; samples++; if(out_dut!==out_ref) errors++; end
  initial begin
    rst_n=0;data_in=0;#3;samples++;if(out_dut!==out_ref)errors++;@(negedge clk_slow);rst_n=1;
    for(i=0;i<80;i++) begin
      @(negedge clk_fast); data_in=(i%17==0); if(i%20==3) begin #3; samples++; if(out_dut!==out_ref)errors++; end
    end
    #10 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
