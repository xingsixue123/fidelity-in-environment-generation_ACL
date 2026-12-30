`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; reg [3:0] mul_a,mul_b; wire [7:0] mul_out_r,mul_out_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_d));
  task check; begin #1; samples=samples+1;
    if(mul_out_r!==mul_out_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t a=%d b=%d ref=%h dut=%h",$time,mul_a,mul_b,mul_out_r,mul_out_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; mul_a=0; mul_b=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(k=0;k<3000;k=k+1) begin @(negedge clk); mul_a=$urandom; mul_b=$urandom; end
    @(negedge clk); rst_n=0; mul_a=4'hF; mul_b=4'hF; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
