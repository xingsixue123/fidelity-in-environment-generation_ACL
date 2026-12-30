`timescale 1ns/1ps
module tb;
reg [7:0] in_A,in_B; reg [1:0] in_operation;
wire [7:0] out_c_ref,out_c_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));
task sample;begin #1;samples=samples+1;if({out_c_ref} !== {out_c_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin in_A=$urandom; in_B=$urandom; in_operation=i[1:0]; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
