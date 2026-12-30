`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic data;
logic data_valid;
logic match_ref;
logic match_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(match_ref !== 1'bx && match_ref !== match_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
data=0; data_valid=0;
for(integer i=0;i<500;i=i+1) begin
  @(negedge clk);
  data=$urandom;
data_valid=$urandom;
  rst_n=(i<2 || (i>=250 && i<252)) ? 0 : 1;
  
if(i>=10 && i<22) begin data=(4'b0110 >> (13-i)%4) & 1; data_valid=1; end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
