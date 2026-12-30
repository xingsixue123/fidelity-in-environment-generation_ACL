`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst=0;
reg data=0;
wire flag_r,flag_d;
RefModule ref_inst(.clk(clk),.rst(rst),.data(data),.flag(flag_r));
TopModule dut_inst(.clk(clk),.rst(rst),.data(data),.flag(flag_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((flag_r !== flag_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob012_state_machine_overlapping_sequence_detection",$time);end end endtask
initial rst=0;
integer k; initial begin
#2; check; #18;
rst=1;
data=0;
for(k=0;k<550;k=k+1) begin @(negedge clk); #1;
data=(k<120 ? ((7'b1011011 >> (7-1-(k%7))) & 1) : ($random & 1));
if(k%137==136) rst=0; else rst=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
