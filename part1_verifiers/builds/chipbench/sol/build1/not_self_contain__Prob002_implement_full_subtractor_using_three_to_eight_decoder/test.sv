`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg  A;
reg  B;
reg  Ci;
wire  D_ref, D_dut;
wire  Co_ref, Co_dut;
RefModule ref_inst(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule dut_inst(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({D_ref,Co_ref} !== {D_dut,Co_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{D_ref,Co_ref},{D_dut,Co_dut}); end end
end
integer step;
initial begin
 A=0;
 B=0;
 Ci=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 A=$urandom;
 B=$urandom;
 Ci=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
