`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,mode; wire [3:0] number_r,number_d; wire zero_r,zero_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_r),.zero(zero_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_d),.zero(zero_d));
  task check; begin #1; samples=samples+1;
    if({number_r,zero_r}!=={number_d,zero_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t mode=%b ref=%h%b dut=%h%b",$time,mode,number_r,zero_r,number_d,zero_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; mode=1;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(30) @(negedge clk);
    @(negedge clk); mode=0; repeat(30) @(negedge clk);
    for(k=0;k<4000;k=k+1) begin @(negedge clk); mode=$urandom; end
    @(negedge clk); rst_n=0; mode=0; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(30) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
