`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [6:0] Opcode;
  wire  ALUSrc_ref;
  wire  ALUSrc_dut;
  wire  MemtoReg_ref;
  wire  MemtoReg_dut;
  wire  RegWrite_ref;
  wire  RegWrite_dut;
  wire  MemRead_ref;
  wire  MemRead_dut;
  wire  MemWrite_ref;
  wire  MemWrite_dut;
  wire [1:0] ALUOp_ref;
  wire [1:0] ALUOp_dut;
  wire  Branch_ref;
  wire  Branch_dut;
  wire  JalrSel_ref;
  wire  JalrSel_dut;
  wire [1:0] RWSel_ref;
  wire [1:0] RWSel_dut;
  RefModule good(.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
  TopModule dut(.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^ALUSrc_ref !== 1'bx) && (ALUSrc_ref !== ALUSrc_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ALUSrc t=%0t ref=%h dut=%h",$time,ALUSrc_ref,ALUSrc_dut); end
      if ((^MemtoReg_ref !== 1'bx) && (MemtoReg_ref !== MemtoReg_dut)) begin errors=errors+1; if (errors<8) $display("mismatch MemtoReg t=%0t ref=%h dut=%h",$time,MemtoReg_ref,MemtoReg_dut); end
      if ((^RegWrite_ref !== 1'bx) && (RegWrite_ref !== RegWrite_dut)) begin errors=errors+1; if (errors<8) $display("mismatch RegWrite t=%0t ref=%h dut=%h",$time,RegWrite_ref,RegWrite_dut); end
      if ((^MemRead_ref !== 1'bx) && (MemRead_ref !== MemRead_dut)) begin errors=errors+1; if (errors<8) $display("mismatch MemRead t=%0t ref=%h dut=%h",$time,MemRead_ref,MemRead_dut); end
      if ((^MemWrite_ref !== 1'bx) && (MemWrite_ref !== MemWrite_dut)) begin errors=errors+1; if (errors<8) $display("mismatch MemWrite t=%0t ref=%h dut=%h",$time,MemWrite_ref,MemWrite_dut); end
      if ((^ALUOp_ref !== 1'bx) && (ALUOp_ref !== ALUOp_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ALUOp t=%0t ref=%h dut=%h",$time,ALUOp_ref,ALUOp_dut); end
      if ((^Branch_ref !== 1'bx) && (Branch_ref !== Branch_dut)) begin errors=errors+1; if (errors<8) $display("mismatch Branch t=%0t ref=%h dut=%h",$time,Branch_ref,Branch_dut); end
      if ((^JalrSel_ref !== 1'bx) && (JalrSel_ref !== JalrSel_dut)) begin errors=errors+1; if (errors<8) $display("mismatch JalrSel t=%0t ref=%h dut=%h",$time,JalrSel_ref,JalrSel_dut); end
      if ((^RWSel_ref !== 1'bx) && (RWSel_ref !== RWSel_dut)) begin errors=errors+1; if (errors<8) $display("mismatch RWSel t=%0t ref=%h dut=%h",$time,RWSel_ref,RWSel_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    Opcode='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      Opcode=i%128;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
