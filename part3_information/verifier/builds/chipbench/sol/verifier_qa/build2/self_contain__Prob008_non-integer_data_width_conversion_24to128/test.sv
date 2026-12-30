`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg valid_in;
reg [23:0] data_in;
wire valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_dut),.data_out(data_out_dut));
task check; begin samples=samples+1;
if (valid_out_ref!==1'bx && valid_out_ref !== valid_out_dut) errors=errors+1;
for(j=0;j<128;j=j+1) if(data_out_ref[j]!==1'bx && data_out_ref[j]!==data_out_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
valid_in=0;
data_in=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
valid_in=($urandom % 2);
data_in=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
