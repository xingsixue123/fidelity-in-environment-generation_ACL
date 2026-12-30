`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [7:0] A;
  wire [15:0] B_ref;
  wire [15:0] B_dut;
  RefModule good(.A(A), .B(B_ref));
  TopModule dut(.A(A), .B(B_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^B_ref !== 1'bx) && (B_ref !== B_dut)) begin errors=errors+1; if (errors<8) $display("mismatch B t=%0t ref=%h dut=%h",$time,B_ref,B_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    A='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      A=i%256;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
