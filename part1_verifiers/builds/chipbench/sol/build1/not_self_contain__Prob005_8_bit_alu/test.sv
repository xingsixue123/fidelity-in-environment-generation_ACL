`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule ref_inst(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule dut_inst(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({out_c_ref} !== {out_c_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{out_c_ref},{out_c_dut}); end end
end
integer step;
initial begin
 in_A=0;
 in_B=0;
 in_operation=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 in_A=$urandom;
 in_B=$urandom;
 in_operation=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
