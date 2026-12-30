`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
wire [5:0] second_ref, second_dut;
wire [5:0] minute_ref, minute_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.second(second_ref),.minute(minute_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.second(second_dut),.minute(minute_dut));
task check; begin samples=samples+1;
for(j=0;j<6;j=j+1) if(second_ref[j]!==1'bx && second_ref[j]!==second_dut[j]) errors=errors+1;
for(j=0;j<6;j=j+1) if(minute_ref[j]!==1'bx && minute_ref[j]!==minute_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<8000;i=i+1) begin
@(negedge clk);
#1; check; @(posedge clk); #1; check;
if(i==7000) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
