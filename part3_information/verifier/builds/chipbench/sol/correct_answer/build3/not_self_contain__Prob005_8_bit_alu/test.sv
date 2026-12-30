`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] out_c_ref;
  wire [7:0] out_c_dut;
  RefModule good(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule dut(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^out_c_ref !== 1'bx) && (out_c_ref !== out_c_dut)) begin errors=errors+1; if (errors<8) $display("mismatch out_c t=%0t ref=%h dut=%h",$time,out_c_ref,out_c_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    in_A='0;
    in_B='0;
    in_operation='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      in_A=$urandom;
      in_B=$urandom;
      in_operation=$urandom;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
