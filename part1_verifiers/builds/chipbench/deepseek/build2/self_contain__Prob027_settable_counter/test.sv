`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,set; reg [3:0] set_num; wire zero_r,zero_d; wire [3:0] number_r,number_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_r),.number(number_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_d),.number(number_d));
  task check; begin #1; samples=samples+1;
    if({zero_r,number_r}!=={zero_d,number_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%b%h dut=%b%h",$time,zero_r,number_r,zero_d,number_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; set=0; set_num=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    @(negedge clk); set=1; set_num=4'hA; @(negedge clk); set=0;
    @(negedge clk); set=1; set_num=4'h0; @(negedge clk); set=0;
    @(negedge clk); set=1; set_num=4'hF; @(negedge clk); set=0;
    for(k=0;k<4000;k=k+1) begin @(negedge clk); set=$urandom; set_num=$urandom; end
    @(negedge clk); rst_n=0; set=1; set_num=4'h5; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
