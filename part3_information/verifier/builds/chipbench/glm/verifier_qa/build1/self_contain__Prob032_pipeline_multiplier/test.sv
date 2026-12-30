`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n; reg [3:0] mul_a,mul_b; logic [7:0] out_ref,out_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.mul_a,.mul_b,.mul_out(out_ref)); TopModule dut(.clk,.rst_n,.mul_a,.mul_b,.mul_out(out_dut));
  always @(posedge clk) begin #1; samples++; if(out_dut!==out_ref) errors++; end
  initial begin
    rst_n=0;mul_a=0;mul_b=0;#3;samples++;if(out_dut!==out_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<1000;i++) begin @(negedge clk); mul_a=$urandom&15; mul_b=$urandom&15; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
