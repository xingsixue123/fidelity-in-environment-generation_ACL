`timescale 1ns/1ps
module tb;
logic [7:0] in_A;
logic [7:0] in_B;
logic [1:0] in_operation;
logic [7:0] out_c_ref;
logic [7:0] out_c_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<8;k=k+1) if(out_c_ref[k] !== 1'bx && out_c_ref[k] !== out_c_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

in_A=0; in_B=0; in_operation=0;
for(integer i=0;i<250;i=i+1) begin
  @(negedge tick);
  in_A=$urandom;
in_B=$urandom;
in_operation=$urandom;
  
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
