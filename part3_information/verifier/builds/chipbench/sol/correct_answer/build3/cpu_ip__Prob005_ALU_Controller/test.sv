`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] Operation_ref;
  wire [3:0] Operation_dut;
  RefModule good(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
  TopModule dut(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^Operation_ref !== 1'bx) && (Operation_ref !== Operation_dut)) begin errors=errors+1; if (errors<8) $display("mismatch Operation t=%0t ref=%h dut=%h",$time,Operation_ref,Operation_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    ALUOp='0;
    Funct7='0;
    Funct3='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      ALUOp=(i/24)%4;
      Funct7=(i%3==0) ? 7'b0100000 : ((i%3==1) ? 7'b0000000 : 7'b0000101);
      Funct3=(i/3)%8;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
