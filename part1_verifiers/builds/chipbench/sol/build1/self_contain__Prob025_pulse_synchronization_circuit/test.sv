`timescale 1ns/1ps
module tb;
reg clk_fast=0; initial forever #5 clk_fast=~clk_fast;
reg clk_slow=0; initial forever #50 clk_slow=~clk_slow;
reg  rst_n;
reg  data_in;
wire  data_out_ref, data_out_dut;
RefModule ref_inst(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule dut_inst(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
integer errors=0,samples=0;
always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({data_out_ref} !== {data_out_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{data_out_ref},{data_out_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 data_in=0;
 #17;
 rst_n=1;
 for(step=0;step<450;step=step+1) begin
 @(negedge clk_fast);
 rst_n=($urandom_range(0,149)==0)?0:1;
 data_in=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
