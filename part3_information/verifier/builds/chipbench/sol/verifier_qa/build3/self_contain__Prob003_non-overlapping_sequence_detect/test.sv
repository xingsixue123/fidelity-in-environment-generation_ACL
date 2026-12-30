`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic data;
logic match_ref;
logic not_match_ref;
logic match_dut;
logic not_match_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.data(data),.match(match_ref),.not_match(not_match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.match(match_dut),.not_match(not_match_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(match_ref !== 1'bx && match_ref !== match_dut) bad=1;
if(not_match_ref !== 1'bx && not_match_ref !== not_match_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
data=0;
for(integer i=0;i<350;i=i+1) begin
  @(negedge clk);
  data=$urandom;
  rst_n=(i<2 || (i>=175 && i<177)) ? 0 : 1;
  
if(i>=10 && i<22) data=(6'b011100 >> (15-i)%6) & 1;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
