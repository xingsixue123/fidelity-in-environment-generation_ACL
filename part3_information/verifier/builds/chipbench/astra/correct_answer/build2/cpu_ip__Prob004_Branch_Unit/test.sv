`timescale 1ns/1ps
module tb;
  reg [8:0] Cur_PC = 0;
  reg [31:0] Imm = 0;
  reg JalrSel = 0;
  reg Branch = 0;
  reg [31:0] AluResult = 0;
  wire [31:0] PC_Imm_ref, PC_Imm_dut;
  wire [31:0] PC_Four_ref, PC_Four_dut;
  wire [31:0] BrPC_ref, BrPC_dut;
  wire PcSel_ref, PcSel_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hdaa66d2b;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
  TopModule dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (PC_Imm_dut !== PC_Imm_ref)) begin
          bad=1;
          if(errors<8) $display("PC_Imm at %0t: expected %h, got %h", $time, PC_Imm_ref, PC_Imm_dut);
        end
        if ((1) && (PC_Four_dut !== PC_Four_ref)) begin
          bad=1;
          if(errors<8) $display("PC_Four at %0t: expected %h, got %h", $time, PC_Four_ref, PC_Four_dut);
        end
        if ((1) && (BrPC_dut !== BrPC_ref)) begin
          bad=1;
          if(errors<8) $display("BrPC at %0t: expected %h, got %h", $time, BrPC_ref, BrPC_dut);
        end
        if ((1) && (PcSel_dut !== PcSel_ref)) begin
          bad=1;
          if(errors<8) $display("PcSel at %0t: expected %h, got %h", $time, PcSel_ref, PcSel_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;

    for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
      Cur_PC=i; {JalrSel,Branch}=j>>1; AluResult={rng(0),1'b0}|(j&1);
      case(i%5) 0:Imm=0;1:Imm=32'hffffffff;2:Imm=32'h80000000;3:Imm=32'h7fffffff;4:Imm=rng(0);endcase
      tick();
    end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
