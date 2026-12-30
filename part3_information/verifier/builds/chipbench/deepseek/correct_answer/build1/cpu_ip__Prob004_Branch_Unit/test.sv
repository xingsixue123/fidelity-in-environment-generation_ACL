`timescale 1ns/1ps
module tb;
  reg [8:0] Cur_PC;
  reg [31:0] Imm;
  reg JalrSel;
  reg Branch;
  reg [31:0] AluResult;
  wire [31:0] PC_Imm_ref;
  wire [31:0] PC_Imm_dut;
  wire [31:0] PC_Four_ref;
  wire [31:0] PC_Four_dut;
  wire [31:0] BrPC_ref;
  wire [31:0] BrPC_dut;
  wire PcSel_ref;
  wire PcSel_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref} !== {PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
  TopModule dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
  initial begin
    Cur_PC = 9'd0;
    Imm = 32'd0;
    JalrSel = 1'b0;
    Branch = 1'b0;
    AluResult = 32'd0;
    Cur_PC=9'd0; Imm=32'd0; JalrSel=0; Branch=0; AluResult=32'd0; #1 check;
    Cur_PC=9'h1ff; Imm=32'hffffffff; JalrSel=1; Branch=0; AluResult=32'h80000000; #1 check;
    Cur_PC=9'h123; Imm=32'h00000007; JalrSel=0; Branch=1; AluResult=32'h00000001; #1 check;
    for (i=0;i<300;i=i+1) begin
      Cur_PC = $urandom; Imm = $urandom; JalrSel = $urandom; Branch = $urandom;
      AluResult = $urandom;
      case (i%4)
        0: AluResult[0] = 1'b1;
        1: AluResult[0] = 1'b0;
        default: ;
      endcase
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
