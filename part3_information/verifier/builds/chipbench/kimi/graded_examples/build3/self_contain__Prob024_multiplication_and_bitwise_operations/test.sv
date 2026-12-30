`timescale 1ns/1ps
module tb;
reg [7:0] A;
wire [15:0] B_ref,B_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.A(A),.B(B_ref));
TopModule dut(.A(A),.B(B_dut));
task sample;begin #1;samples=samples+1;if({B_ref} !== {B_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin A=i[7:0]; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
