`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg  valid_in;
reg [23:0] data_in;
wire  valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_dut),.data_out(data_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (valid_out_dut !== valid_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch valid_out at %0t: ref=%h dut=%h",$time,valid_out_ref,valid_out_dut); end
if (data_out_dut !== data_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch data_out at %0t: ref=%h dut=%h",$time,data_out_ref,data_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
valid_in=0;
data_in=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
valid_in=(k%17<12);
data_in=k*24'h1c0357;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
