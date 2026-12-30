`timescale 1ns/1ps
module tb;
reg A,B,Ci;
wire D_ref,D_dut;
wire Co_ref,Co_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule dut(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));
task sample;begin #1;samples=samples+1;if({D_ref,Co_ref} !== {D_dut,Co_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin {A,B,Ci}=i[2:0]; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
