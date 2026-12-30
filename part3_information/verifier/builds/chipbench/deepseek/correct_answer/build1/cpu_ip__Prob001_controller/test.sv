`timescale 1ns/1ps
module tb;
  reg [6:0] Opcode;
  wire ALUSrc_ref;
  wire ALUSrc_dut;
  wire MemtoReg_ref;
  wire MemtoReg_dut;
  wire RegWrite_ref;
  wire RegWrite_dut;
  wire MemRead_ref;
  wire MemRead_dut;
  wire MemWrite_ref;
  wire MemWrite_dut;
  wire [1:0] ALUOp_ref;
  wire [1:0] ALUOp_dut;
  wire Branch_ref;
  wire Branch_dut;
  wire JalrSel_ref;
  wire JalrSel_dut;
  wire [1:0] RWSel_ref;
  wire [1:0] RWSel_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,ALUOp_ref,Branch_ref,JalrSel_ref,RWSel_ref} !== {ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,ALUOp_dut,Branch_dut,JalrSel_dut,RWSel_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
  TopModule dut (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));
  initial begin
    Opcode = 7'd0;
    for (i=0;i<128;i=i+1) begin
      Opcode = i[6:0];
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #50000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
