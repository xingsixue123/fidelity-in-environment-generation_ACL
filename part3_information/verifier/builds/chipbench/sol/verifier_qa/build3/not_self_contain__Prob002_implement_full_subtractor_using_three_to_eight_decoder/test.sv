`timescale 1ns/1ps
module tb;
logic A;
logic B;
logic Ci;
logic D_ref;
logic Co_ref;
logic D_dut;
logic Co_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule dut(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(D_ref !== 1'bx && D_ref !== D_dut) bad=1;
if(Co_ref !== 1'bx && Co_ref !== Co_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

A=0; B=0; Ci=0;
for(integer i=0;i<100;i=i+1) begin
  @(negedge tick);
  A=$urandom;
B=$urandom;
Ci=$urandom;
  
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
