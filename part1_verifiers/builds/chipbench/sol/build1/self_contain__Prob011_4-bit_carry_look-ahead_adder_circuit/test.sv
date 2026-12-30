`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [3:0] A_in;
reg [3:0] B_in;
reg  C_1;
wire [3:0] S_ref, S_dut;
wire  CO_ref, CO_dut;
RefModule ref_inst(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule dut_inst(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({S_ref,CO_ref} !== {S_dut,CO_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{S_ref,CO_ref},{S_dut,CO_dut}); end end
end
integer step;
initial begin
 A_in=0;
 B_in=0;
 C_1=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 A_in=$urandom;
 B_in=$urandom;
 C_1=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
