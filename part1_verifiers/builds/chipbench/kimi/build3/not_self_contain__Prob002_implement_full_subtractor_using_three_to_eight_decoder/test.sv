`timescale 1ps/1ps
module tb;
  logic A,B,Ci;wire D,Co,rD,rCo;integer errors=0,samples=0,k;
  RefModule refm(A,B,Ci,D,Co);TopModule dut(.A(A),.B(B),.Ci(Ci),.D(rD),.Co(rCo));
  initial for(k=0;k<8;k=k+1)begin {A,B,Ci}=k;#1;samples=samples+1;if({D,Co}!=={rD,rCo})errors=errors+1;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
