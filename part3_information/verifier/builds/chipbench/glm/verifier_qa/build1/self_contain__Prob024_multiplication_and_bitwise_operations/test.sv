`timescale 1ps/1ps
module tb;
  reg clk=0; reg [7:0] A; logic [15:0] B_ref,B_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.A(A),.B(B_ref)); TopModule dut(.A(A),.B(B_dut));
  always @(posedge clk) begin #1; samples++; if(B_dut!==B_ref) errors++; end
  initial begin
    for(i=0;i<1000;i++) begin @(negedge clk); A=$urandom&255; end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
