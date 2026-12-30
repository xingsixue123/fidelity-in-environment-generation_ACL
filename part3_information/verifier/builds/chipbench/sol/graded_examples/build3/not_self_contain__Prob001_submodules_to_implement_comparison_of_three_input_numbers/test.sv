`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg [7:0] a;
  reg [7:0] b;
  reg [7:0] c;
  wire [7:0] ref_d, dut_d;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(ref_d));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(dut_d));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_d} !== {dut_d}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial a=0;
  initial b=0;
  initial c=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      a=$urandom;
      b=$urandom;
      c=$urandom;
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst_n=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst_n=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module slave_mod(input clk,input rst_n,input [7:0] a,b,output reg [8:0] c_out);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) c_out<=0;
    else c_out <= (a<b) ? a : b;
endmodule
