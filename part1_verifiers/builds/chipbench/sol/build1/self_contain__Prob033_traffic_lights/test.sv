`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  pass_request;
wire [7:0] clock_ref, clock_dut;
wire  red_ref, red_dut;
wire  yellow_ref, yellow_dut;
wire  green_ref, green_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({clock_ref,red_ref,yellow_ref,green_ref} !== {clock_dut,red_dut,yellow_dut,green_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{clock_ref,red_ref,yellow_ref,green_ref},{clock_dut,red_dut,yellow_dut,green_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 pass_request=0;
 #17;
 rst_n=1;
 for(step=0;step<600;step=step+1) begin
 @(negedge clk);
 rst_n=1;
 pass_request=(step%220>=100 && step%220<105);
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
