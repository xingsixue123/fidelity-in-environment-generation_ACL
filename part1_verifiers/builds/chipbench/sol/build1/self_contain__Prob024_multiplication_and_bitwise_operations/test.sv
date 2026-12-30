`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [7:0] A;
wire [15:0] B_ref, B_dut;
RefModule ref_inst(.A(A),.B(B_ref));
TopModule dut_inst(.A(A),.B(B_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({B_ref} !== {B_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{B_ref},{B_dut}); end end
end
integer step;
initial begin
 A=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 A=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
