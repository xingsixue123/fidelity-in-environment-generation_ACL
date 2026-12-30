`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
wire [5:0] second_ref, second_dut;
wire [5:0] minute_ref, minute_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.second(second_ref),.minute(minute_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.second(second_dut),.minute(minute_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (second_dut !== second_ref) begin errors=errors+1; if (errors<8) $display("Mismatch second at %0t: ref=%h dut=%h",$time,second_ref,second_dut); end
if (minute_dut !== minute_ref) begin errors=errors+1; if (errors<8) $display("Mismatch minute at %0t: ref=%h dut=%h",$time,minute_ref,minute_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<3800;k=k+1) begin
@(negedge clk);
#1; check();
if (k==1900) begin rst_n=0; #1; check(); end
if (k==1901) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
