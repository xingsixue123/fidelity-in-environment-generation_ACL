`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg  A;
  reg  B;
  reg  Ci;
  wire  D_ref;
  wire  D_dut;
  wire  Co_ref;
  wire  Co_dut;
  RefModule good(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule dut(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^D_ref !== 1'bx) && (D_ref !== D_dut)) begin errors=errors+1; if (errors<8) $display("mismatch D t=%0t ref=%h dut=%h",$time,D_ref,D_dut); end
      if ((^Co_ref !== 1'bx) && (Co_ref !== Co_dut)) begin errors=errors+1; if (errors<8) $display("mismatch Co t=%0t ref=%h dut=%h",$time,Co_ref,Co_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    A='0;
    B='0;
    Ci='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      A=i%2;
      B=(i/2)%2;
      Ci=(i/4)%2;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
