`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg pass_request=0;
wire [7:0] clock_r,clock_d;
wire red_r,red_d;
wire yellow_r,yellow_d;
wire green_r,green_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_r),.red(red_r),.yellow(yellow_r),.green(green_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_d),.red(red_d),.yellow(yellow_d),.green(green_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((clock_r !== clock_d) || (red_r !== red_d) || (yellow_r !== yellow_d) || (green_r !== green_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob033_traffic_lights",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
pass_request=0;
for(k=0;k<500;k=k+1) begin @(negedge clk); #1;
pass_request=(k%90==50);
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
