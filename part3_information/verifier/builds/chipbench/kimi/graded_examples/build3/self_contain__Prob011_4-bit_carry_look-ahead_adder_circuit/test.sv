`timescale 1ns/1ps
module tb;
reg [3:0] A_in,B_in; reg C_1;
wire [3:0] S_ref,S_dut;
wire CO_ref,CO_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
task sample;begin #1;samples=samples+1;if({S_ref,CO_ref} !== {S_dut,CO_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin A_in=$urandom;B_in=$urandom;C_1=$urandom; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
