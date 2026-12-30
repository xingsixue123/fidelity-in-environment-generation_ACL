`timescale 1ns/1ps
module tb;
  reg [7:0] A; wire [15:0] B_r,B_d;
  integer errors=0,samples=0,k;
  RefModule r(.A(A),.B(B_r));
  TopModule d(.A(A),.B(B_d));
  task automatic apply; input [7:0] a; begin A=a; #1; samples=samples+1;
    if(B_r!==B_d) begin errors=errors+1; if(errors<8) $display("Mismatch A=%h ref=%h dut=%h",a,B_r,B_d); end
  end endtask
  initial begin
    A=0;
    for(k=0;k<256;k=k+1) apply(k);
    for(k=0;k<1000;k=k+1) apply($urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
