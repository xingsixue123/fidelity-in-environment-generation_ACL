`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg data;
reg data_valid;
wire match_ref, match_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_dut));
task check; begin samples=samples+1;
if (match_ref!==1'bx && match_ref !== match_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
data=0;
data_valid=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
data=i<40?((4'b0110>>(3-i%4))&1'b1):($urandom%2);
data_valid=i<40?1:($urandom%2);
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
