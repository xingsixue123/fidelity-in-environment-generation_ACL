`timescale 1ns/1ps
module tb;
  reg [3:0] A_in,B_in; reg C_1; wire [3:0] S_r,S_d; wire CO_r,CO_d;
  integer errors=0,samples=0,a,b,k;
  RefModule r(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_r),.CO(CO_r));
  TopModule d(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_d),.CO(CO_d));
  task automatic apply; input [3:0] aa,bb; input c; begin
    A_in=aa;B_in=bb;C_1=c;#1;samples=samples+1;
    if({S_r,CO_r}!=={S_d,CO_d}) begin errors=errors+1; if(errors<6) $display("Mismatch A=%h B=%h C=%b ref=%h%b dut=%h%b",aa,bb,c,S_r,CO_r,S_d,CO_d); end
  end endtask
  initial begin
    A_in=0;B_in=0;C_1=0;
    for(a=0;a<16;a=a+1) for(b=0;b<16;b=b+1) apply(a,b,0);
    for(a=0;a<16;a=a+1) for(b=0;b<16;b=b+1) apply(a,b,1);
    for(k=0;k<2000;k=k+1) apply($urandom,$urandom,$urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
