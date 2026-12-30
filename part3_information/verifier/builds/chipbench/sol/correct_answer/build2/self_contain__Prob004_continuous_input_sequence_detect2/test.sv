`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg  data;
reg  data_valid;
wire  match_ref, match_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (match_dut !== match_ref) begin errors=errors+1; if (errors<8) $display("Mismatch match at %0t: ref=%h dut=%h",$time,match_ref,match_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
data=0;
data_valid=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
data=((64'b0111000111011001101110000110110001110001011011101010111010010110 >> (63-(k%64))) & 1);
data_valid=(k%11!=6);
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
