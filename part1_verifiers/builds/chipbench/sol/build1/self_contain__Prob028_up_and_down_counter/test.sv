`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  mode;
wire [3:0] number_ref, number_dut;
wire  zero_ref, zero_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_ref),.zero(zero_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_dut),.zero(zero_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({number_ref,zero_ref} !== {number_dut,zero_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{number_ref,zero_ref},{number_dut,zero_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 mode=0;
 #17;
 rst_n=1;
 for(step=0;step<1200;step=step+1) begin
 @(negedge clk);
 rst_n=($urandom_range(0,149)==0)?0:1;
 mode=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
