`timescale 1ns/1ps
module tb;
  reg [8:0] Cur_PC;
  reg [31:0] Imm, AluResult;
  reg JalrSel, Branch;
  wire [31:0] PC_Imm_r, PC_Four_r, BrPC_r, PC_Imm_d, PC_Four_d, BrPC_d;
  wire PcSel_r, PcSel_d;
  integer errors = 0, samples = 0, k;

  RefModule r(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
    .AluResult(AluResult), .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r),
    .BrPC(BrPC_r), .PcSel(PcSel_r));
  TopModule d(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
    .AluResult(AluResult), .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d),
    .BrPC(BrPC_d), .PcSel(PcSel_d));

  task automatic apply;
    input [8:0] pc;
    input [31:0] im, alu;
    input js, br;
    begin
      Cur_PC=pc; Imm=im; AluResult=alu; JalrSel=js; Branch=br;
      #1;
      samples = samples + 1;
      if ({PC_Imm_r,PC_Four_r,BrPC_r,PcSel_r} !== {PC_Imm_d,PC_Four_d,BrPC_d,PcSel_d}) begin
        errors = errors + 1;
        if (errors < 8) $display("Mismatch pc=%h imm=%h alu=%h js=%b br=%b", pc,im,alu,js,br);
      end
    end
  endtask

  initial begin
    Cur_PC=0; Imm=0; JalrSel=0; Branch=0; AluResult=0;
    apply(9'h000,32'h00000000,32'h00000000,0,0);
    apply(9'h1FF,32'hFFFFFFFF,32'h00000001,0,1);
    apply(9'h1FF,32'h00000004,32'hFFFFFFFE,1,0);
    apply(9'h100,32'h80000000,32'h80000000,1,1);
    apply(9'h0AB,32'h7FFFFFFF,32'h00000000,0,1);
    apply(9'h0AB,32'h7FFFFFFF,32'h00000001,0,1);
    for (k = 0; k < 3000; k = k + 1)
      apply($urandom, $urandom, $urandom, $urandom, $urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
