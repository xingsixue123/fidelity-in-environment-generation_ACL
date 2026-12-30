`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [3:0] mul_a;
logic [3:0] mul_b;
logic [7:0] mul_out_ref;
logic [7:0] mul_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<8;k=k+1) if(mul_out_ref[k] !== 1'bx && mul_out_ref[k] !== mul_out_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
mul_a=0; mul_b=0;
for(integer i=0;i<200;i=i+1) begin
  @(negedge clk);
  mul_a=$urandom;
mul_b=$urandom;
  rst_n=(i<2 || (i>=100 && i<102)) ? 0 : 1;
  
if(i<3) begin mul_a=0;mul_b=0;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
