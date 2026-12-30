`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  set;
reg  boost;
reg [9:0] money;
wire [9:0] remain_ref, remain_dut;
wire  yellow_ref, yellow_dut;
wire  red_ref, red_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.set(set),.boost(boost),.money(money),.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.set(set),.boost(boost),.money(money),.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({remain_ref,yellow_ref,red_ref} !== {remain_dut,yellow_dut,red_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{remain_ref,yellow_ref,red_ref},{remain_dut,yellow_dut,red_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 set=0;
 boost=0;
 money=0;
 #17;
 rst_n=1;
 for(step=0;step<1200;step=step+1) begin
 @(negedge clk);
 rst_n=($urandom_range(0,149)==0)?0:1;
 set=$urandom;
 boost=$urandom;
 money=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
