`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg  JalrSel;
  reg  Branch;
  reg [31:0] AluResult;
  wire [31:0] ref_PC_Imm, dut_PC_Imm;
  wire [31:0] ref_PC_Four, dut_PC_Four;
  wire [31:0] ref_BrPC, dut_BrPC;
  wire  ref_PcSel, dut_PcSel;
  RefModule ref_inst (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(ref_PC_Imm), .PC_Four(ref_PC_Four), .BrPC(ref_BrPC), .PcSel(ref_PcSel));
  TopModule dut_inst (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(dut_PC_Imm), .PC_Four(dut_PC_Four), .BrPC(dut_BrPC), .PcSel(dut_PcSel));
  task check;
    begin
      samples=samples+1;
      if ({ref_PC_Imm, ref_PC_Four, ref_BrPC, ref_PcSel} !== {dut_PC_Imm, dut_PC_Four, dut_BrPC, dut_PcSel}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial Cur_PC=0;
  initial Imm=0;
  initial JalrSel=0;
  initial Branch=0;
  initial AluResult=0;
  initial begin
    #2;
    repeat (800) begin
      #5;
      Cur_PC=$urandom;
      Imm=$urandom;
      JalrSel=($urandom%4==0);
      Branch=($urandom%4==0);
      AluResult=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
