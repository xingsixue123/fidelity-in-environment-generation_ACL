`timescale 1ns/1ps
module tb;
logic [7:0] A;
logic [15:0] B_ref;
logic [15:0] B_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.A(A),.B(B_ref));
TopModule dut(.A(A),.B(B_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<16;k=k+1) if(B_ref[k] !== 1'bx && B_ref[k] !== B_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

A=0;
for(integer i=0;i<150;i=i+1) begin
  @(negedge tick);
  A=$urandom;
  
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
