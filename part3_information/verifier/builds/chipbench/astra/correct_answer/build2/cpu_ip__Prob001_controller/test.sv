`timescale 1ns/1ps
module tb;
  reg [6:0] Opcode = 0;
  wire ALUSrc_ref, ALUSrc_dut;
  wire MemtoReg_ref, MemtoReg_dut;
  wire RegWrite_ref, RegWrite_dut;
  wire MemRead_ref, MemRead_dut;
  wire MemWrite_ref, MemWrite_dut;
  wire [1:0] ALUOp_ref, ALUOp_dut;
  wire Branch_ref, Branch_dut;
  wire JalrSel_ref, JalrSel_dut;
  wire [1:0] RWSel_ref, RWSel_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h9e3779b9;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
  TopModule dut (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (ALUSrc_dut !== ALUSrc_ref)) begin
          bad=1;
          if(errors<8) $display("ALUSrc at %0t: expected %h, got %h", $time, ALUSrc_ref, ALUSrc_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (MemtoReg_dut !== MemtoReg_ref)) begin
          bad=1;
          if(errors<8) $display("MemtoReg at %0t: expected %h, got %h", $time, MemtoReg_ref, MemtoReg_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (RegWrite_dut !== RegWrite_ref)) begin
          bad=1;
          if(errors<8) $display("RegWrite at %0t: expected %h, got %h", $time, RegWrite_ref, RegWrite_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (MemRead_dut !== MemRead_ref)) begin
          bad=1;
          if(errors<8) $display("MemRead at %0t: expected %h, got %h", $time, MemRead_ref, MemRead_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (MemWrite_dut !== MemWrite_ref)) begin
          bad=1;
          if(errors<8) $display("MemWrite at %0t: expected %h, got %h", $time, MemWrite_ref, MemWrite_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (ALUOp_dut !== ALUOp_ref)) begin
          bad=1;
          if(errors<8) $display("ALUOp at %0t: expected %h, got %h", $time, ALUOp_ref, ALUOp_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (Branch_dut !== Branch_ref)) begin
          bad=1;
          if(errors<8) $display("Branch at %0t: expected %h, got %h", $time, Branch_ref, Branch_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (JalrSel_dut !== JalrSel_ref)) begin
          bad=1;
          if(errors<8) $display("JalrSel at %0t: expected %h, got %h", $time, JalrSel_ref, JalrSel_dut);
        end
        if (((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h37 || Opcode==7'h17)) && (RWSel_dut !== RWSel_ref)) begin
          bad=1;
          if(errors<8) $display("RWSel at %0t: expected %h, got %h", $time, RWSel_ref, RWSel_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<128;i=i+1) begin Opcode=i; tick(); end
    for(i=0;i<512;i=i+1) begin Opcode=rng(0); tick(); end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
