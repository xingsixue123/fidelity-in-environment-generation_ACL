`timescale 1ps/1ps
module tb;
  reg clk=0; reg [3:0] A_in,B_in; reg C_1; logic [3:0] S_ref,S_dut; logic CO_ref,CO_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref)); TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
  always @(posedge clk) begin #1; samples++; if(S_dut!==S_ref || CO_dut!==CO_ref) errors++; end
  initial begin
    for(i=0;i<1000;i++) begin @(negedge clk); A_in=$urandom&15; B_in=$urandom&15; C_1=$urandom&1; end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
