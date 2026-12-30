`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; wire [3:0] gray_r,gray_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.gray_out(gray_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.gray_out(gray_d));
  task check; begin #1; samples=samples+1;
    if(gray_r!==gray_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t ref=%h dut=%h",$time,gray_r,gray_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(300) @(negedge clk);
    @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(100) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
