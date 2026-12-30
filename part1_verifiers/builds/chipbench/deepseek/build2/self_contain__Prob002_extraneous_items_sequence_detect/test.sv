`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,a; wire match_r,match_d;
  integer errors=0,samples=0,k;
  reg [8:0] pat;
  RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(match_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(match_d));
  task check; begin #1; samples=samples+1;
    if(match_r!==match_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t a=%b ref=%b dut=%b",$time,a,match_r,match_d); end
  end endtask
  always @(posedge clk) check;
  task automatic bit_in; input x; begin @(negedge clk); a=x; end endtask
  initial begin
    rst_n=0; a=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    pat=9'b011000110; for(k=0;k<9;k=k+1) bit_in(pat[8-k]);
    repeat(4) bit_in(0);
    pat=9'b011111110; for(k=0;k<9;k=k+1) bit_in(pat[8-k]);
    repeat(4) bit_in(1);
    for(k=0;k<3500;k=k+1) bit_in($urandom);
    @(negedge clk); rst_n=0; a=1; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) bit_in($urandom);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
