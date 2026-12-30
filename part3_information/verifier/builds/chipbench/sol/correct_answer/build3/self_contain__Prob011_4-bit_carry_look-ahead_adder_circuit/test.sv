`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [3:0] A_in;
  reg [3:0] B_in;
  reg  C_1;
  wire [3:0] S_ref;
  wire [3:0] S_dut;
  wire  CO_ref;
  wire  CO_dut;
  RefModule good(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule dut(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^S_ref !== 1'bx) && (S_ref !== S_dut)) begin errors=errors+1; if (errors<8) $display("mismatch S t=%0t ref=%h dut=%h",$time,S_ref,S_dut); end
      if ((^CO_ref !== 1'bx) && (CO_ref !== CO_dut)) begin errors=errors+1; if (errors<8) $display("mismatch CO t=%0t ref=%h dut=%h",$time,CO_ref,CO_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    A_in='0;
    B_in='0;
    C_1='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<512;i=i+1) begin
      @(negedge tb_clk);
      A_in=i%16;
      B_in=(i/16)%16;
      C_1=(i/256)%2;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
