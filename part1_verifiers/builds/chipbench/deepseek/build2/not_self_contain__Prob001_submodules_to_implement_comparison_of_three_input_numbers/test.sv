`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; reg [7:0] a,b,c;
  wire [7:0] d_r,d_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_d));
  task check; begin #1; samples=samples+1;
    if(d_r!==d_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t ref=%h dut=%h",$time,d_r,d_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; a=0; b=0; c=0;
    check;
    repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(k=0;k<600;k=k+1) begin
      @(negedge clk); a=$urandom; b=$urandom; c=$urandom;
    end
    @(negedge clk); a=8'hAA; b=8'h55; c=8'h00;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=0; a=8'hFF; b=8'hFE; c=8'hFD;
    repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1;
    repeat(5) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
