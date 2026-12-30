`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [7:0] a;
logic [7:0] b;
logic [7:0] c;
logic [7:0] d_ref;
logic [7:0] d_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<8;k=k+1) if(d_ref[k] !== 1'bx && d_ref[k] !== d_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
a=0; b=0; c=0;
for(integer i=0;i<250;i=i+1) begin
  @(negedge clk);
  a=$urandom;
b=$urandom;
c=$urandom;
  rst_n=(i<2 || (i>=125 && i<127)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
