`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst;
reg  data;
wire  flag_ref, flag_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst(rst),.data(data),.flag(flag_ref));
TopModule dut_i(.clk(clk),.rst(rst),.data(data),.flag(flag_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (flag_dut !== flag_ref) begin errors=errors+1; if (errors<8) $display("Mismatch flag at %0t: ref=%h dut=%h",$time,flag_ref,flag_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
data=0;
rst=1;
#1;
rst=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
data=((32'b10110111011110111100010111101111 >> (31-(k%32))) & 1);
#1; check();
if (k==300) begin rst=0; #1; check(); end
if (k==301) begin rst=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
