`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
wire [5:0] second_r,second_d;
wire [5:0] minute_r,minute_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.second(second_r),.minute(minute_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.second(second_d),.minute(minute_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((second_r !== second_d) || (minute_r !== minute_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob026_simple_stopwatch",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
for(k=0;k<3900;k=k+1) begin @(negedge clk); #1;
if(k==3750) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
