`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n; logic [3:0] gray_ref,gray_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.gray_out(gray_ref)); TopModule dut(.clk,.rst_n,.gray_out(gray_dut));
  always @(posedge clk) begin #1; samples++; if(gray_dut!==gray_ref) errors++; end
  initial begin rst_n=0;#3;samples++;if(gray_dut!==gray_ref)errors++;@(negedge clk);rst_n=1;for(i=0;i<80;i++)@(negedge clk);#2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
