`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg [7:0] a;
  reg [7:0] b;
  reg [7:0] c;
  wire [7:0] d_ref;
  wire [7:0] d_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^d_ref !== 1'bx) && (d_ref !== d_dut)) begin errors=errors+1; if (errors<8) $display("mismatch d t=%0t ref=%h dut=%h",$time,d_ref,d_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    a='0;
    b='0;
    c='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      a=$urandom;
      b=$urandom;
      c=$urandom;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
