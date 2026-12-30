`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst;
reg data;
wire flag_ref, flag_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.data(data),.flag(flag_ref));
TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(flag_dut));
task check; begin samples=samples+1;
if (flag_ref!==1'bx && flag_ref !== flag_dut) errors=errors+1;
end endtask
initial begin
rst=0;
data=0;
#1; check; repeat(3) @(negedge clk);
rst=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
data=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst=0;
#1;check;
rst=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
