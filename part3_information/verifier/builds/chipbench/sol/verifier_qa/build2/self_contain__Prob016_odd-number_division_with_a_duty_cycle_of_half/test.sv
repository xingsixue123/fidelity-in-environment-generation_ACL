`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk_in;
reg rst;
wire clk_out7_ref, clk_out7_dut;
initial clk_in=0; always #5 clk_in=~clk_in;
RefModule good(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_ref));
TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_dut));
task check; begin samples=samples+1;
if (clk_out7_ref!==1'bx && clk_out7_ref !== clk_out7_dut) errors=errors+1;
end endtask
initial begin
rst=0;
#1; check; repeat(3) @(negedge clk_in);
rst=1;
for(i=0;i<600;i=i+1) begin
@(negedge clk_in);
#1; check; @(posedge clk_in); #1; check;
if(i==300) begin
rst=0;
#1;check;
rst=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
