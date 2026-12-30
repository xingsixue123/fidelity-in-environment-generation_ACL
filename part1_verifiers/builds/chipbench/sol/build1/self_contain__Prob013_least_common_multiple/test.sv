`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  vld_in;
reg [7:0] A;
reg [7:0] B;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire  vld_out_ref, vld_out_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.vld_in(vld_in),.A(A),.B(B),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.vld_in(vld_in),.A(A),.B(B),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({lcm_out_ref,mcd_out_ref,vld_out_ref} !== {lcm_out_dut,mcd_out_dut,vld_out_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{lcm_out_ref,mcd_out_ref,vld_out_ref},{lcm_out_dut,mcd_out_dut,vld_out_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 vld_in=0;
 A=0;
 B=0;
 #17;
 rst_n=1;
 for(step=0;step<1000;step=step+1) begin
 @(negedge clk);
 rst_n=($urandom_range(0,149)==0)?0:1;
 vld_in=$urandom;
 A=$urandom_range(0,40);
 B=$urandom_range(0,40);
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
