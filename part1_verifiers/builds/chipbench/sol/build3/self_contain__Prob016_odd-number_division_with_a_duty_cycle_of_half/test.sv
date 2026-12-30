`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk_in=0;
reg rst=0;
wire clk_out7_r,clk_out7_d;
RefModule ref_inst(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_r));
TopModule dut_inst(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_d));
always #5 clk_in=~clk_in;
task check; begin samples=samples+1; if((clk_out7_r !== clk_out7_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob016_odd-number_division_with_a_duty_cycle_of_half",$time);end end endtask
initial rst=0;
integer k; initial begin
#2; check; #18;
rst=1;
for(k=0;k<300;k=k+1) begin @(negedge clk_in); #1;
if(k%137==136) rst=0; else rst=1;
#2; check; @(posedge clk_in); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
