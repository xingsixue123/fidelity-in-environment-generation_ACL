`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg  JalrSel;
  reg  Branch;
  reg [31:0] AluResult;
  wire [31:0] PC_Imm_ref;
  wire [31:0] PC_Imm_dut;
  wire [31:0] PC_Four_ref;
  wire [31:0] PC_Four_dut;
  wire [31:0] BrPC_ref;
  wire [31:0] BrPC_dut;
  wire  PcSel_ref;
  wire  PcSel_dut;
  RefModule good(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
  TopModule dut(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^PC_Imm_ref !== 1'bx) && (PC_Imm_ref !== PC_Imm_dut)) begin errors=errors+1; if (errors<8) $display("mismatch PC_Imm t=%0t ref=%h dut=%h",$time,PC_Imm_ref,PC_Imm_dut); end
      if ((^PC_Four_ref !== 1'bx) && (PC_Four_ref !== PC_Four_dut)) begin errors=errors+1; if (errors<8) $display("mismatch PC_Four t=%0t ref=%h dut=%h",$time,PC_Four_ref,PC_Four_dut); end
      if ((^BrPC_ref !== 1'bx) && (BrPC_ref !== BrPC_dut)) begin errors=errors+1; if (errors<8) $display("mismatch BrPC t=%0t ref=%h dut=%h",$time,BrPC_ref,BrPC_dut); end
      if ((^PcSel_ref !== 1'bx) && (PcSel_ref !== PcSel_dut)) begin errors=errors+1; if (errors<8) $display("mismatch PcSel t=%0t ref=%h dut=%h",$time,PcSel_ref,PcSel_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    Cur_PC='0;
    Imm='0;
    JalrSel='0;
    Branch='0;
    AluResult='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      Cur_PC=(i*17)%512;
      Imm=$urandom;
      JalrSel=((i/2)%2);
      Branch=((i/4)%2);
      AluResult=(i%2) ? $urandom : ($urandom & 32'hfffffffe);
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
