`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg pass_request;
wire [7:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));
task check; begin samples=samples+1;
for(j=0;j<8;j=j+1) if(clock_ref[j]!==1'bx && clock_ref[j]!==clock_dut[j]) errors=errors+1;
if (red_ref!==1'bx && red_ref !== red_dut) errors=errors+1;
if (yellow_ref!==1'bx && yellow_ref !== yellow_dut) errors=errors+1;
if (green_ref!==1'bx && green_ref !== green_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
pass_request=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<650;i=i+1) begin
@(negedge clk);
pass_request=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==325) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
