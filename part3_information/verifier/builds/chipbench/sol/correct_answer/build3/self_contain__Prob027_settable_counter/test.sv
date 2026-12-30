`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg  set;
  reg [3:0] set_num;
  wire  zero_ref;
  wire  zero_dut;
  wire [3:0] number_ref;
  wire [3:0] number_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^zero_ref !== 1'bx) && (zero_ref !== zero_dut)) begin errors=errors+1; if (errors<8) $display("mismatch zero t=%0t ref=%h dut=%h",$time,zero_ref,zero_dut); end
      if ((^number_ref !== 1'bx) && (number_ref !== number_dut)) begin errors=errors+1; if (errors<8) $display("mismatch number t=%0t ref=%h dut=%h",$time,number_ref,number_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    set='0;
    set_num='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      set=(i%31==0 || i%31==1);
      set_num=i%16;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
