`timescale 1ns/1ps
module tb;
logic [3:0] A_in;
logic [3:0] B_in;
logic C_1;
logic [3:0] S_ref;
logic CO_ref;
logic [3:0] S_dut;
logic CO_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<4;k=k+1) if(S_ref[k] !== 1'bx && S_ref[k] !== S_dut[k]) bad=1;
if(CO_ref !== 1'bx && CO_ref !== CO_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

A_in=0; B_in=0; C_1=0;
for(integer i=0;i<150;i=i+1) begin
  @(negedge tick);
  A_in=$urandom;
B_in=$urandom;
C_1=$urandom;
  
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
