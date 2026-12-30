`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst;
reg  signed_div_i;
reg  start_i;
reg  annul_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
wire [63:0] result_o_ref, result_o_dut;
wire  ready_o_ref, ready_o_dut;
RefModule ref_inst(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.start_i(start_i),.annul_i(annul_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule dut_inst(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.start_i(start_i),.annul_i(annul_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.result_o(result_o_dut),.ready_o(ready_o_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({result_o_ref,ready_o_ref} !== {result_o_dut,ready_o_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{result_o_ref,ready_o_ref},{result_o_dut,ready_o_dut}); end end
end
integer step;
initial begin
 rst=1;
 signed_div_i=0;
 start_i=0;
 annul_i=0;
 opdata1_i=0;
 opdata2_i=0;
 #17;
 rst=0;
 for(step=0;step<1000;step=step+1) begin
 @(negedge clk);
 rst=0;
 signed_div_i=$urandom;
 start_i=(step%100)<45;
 annul_i=(step%200==120);
 opdata1_i=$urandom;
 opdata2_i=(step%300==0)?0:($urandom|1);
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
