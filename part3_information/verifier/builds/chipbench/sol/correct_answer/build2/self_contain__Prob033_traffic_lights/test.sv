`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg  pass_request;
wire [7:0] clock_ref, clock_dut;
wire  red_ref, red_dut;
wire  yellow_ref, yellow_dut;
wire  green_ref, green_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (clock_dut !== clock_ref) begin errors=errors+1; if (errors<8) $display("Mismatch clock at %0t: ref=%h dut=%h",$time,clock_ref,clock_dut); end
if (red_dut !== red_ref) begin errors=errors+1; if (errors<8) $display("Mismatch red at %0t: ref=%h dut=%h",$time,red_ref,red_dut); end
if (yellow_dut !== yellow_ref) begin errors=errors+1; if (errors<8) $display("Mismatch yellow at %0t: ref=%h dut=%h",$time,yellow_ref,yellow_dut); end
if (green_dut !== green_ref) begin errors=errors+1; if (errors<8) $display("Mismatch green at %0t: ref=%h dut=%h",$time,green_ref,green_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
pass_request=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<500;k=k+1) begin
@(negedge clk);
pass_request=(k%53==28);
#1; check();
if (k==250) begin rst_n=0; #1; check(); end
if (k==251) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
