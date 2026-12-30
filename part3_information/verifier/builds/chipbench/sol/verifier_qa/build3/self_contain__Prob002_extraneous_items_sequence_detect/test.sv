`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic a;
logic match_ref;
logic match_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.a(a),.match(match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(match_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(match_ref !== 1'bx && match_ref !== match_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
a=0;
for(integer i=0;i<700;i=i+1) begin
  @(negedge clk);
  a=$urandom;
  rst_n=(i<2 || (i>=350 && i<352)) ? 0 : 1;
  
if(i>=10 && i<19) a=(9'b011101110 >> (18-i)) & 1;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
