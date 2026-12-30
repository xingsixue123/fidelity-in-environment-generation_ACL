`timescale 1ns/1ps
module tb;
  reg [6:0] Opcode=0;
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
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
  TopModule dut_inst(.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(ALUSrc_ref, ALUSrc_dut, 1) ||
          !same(MemtoReg_ref, MemtoReg_dut, 1) ||
          !same(RegWrite_ref, RegWrite_dut, 1) ||
          !same(MemRead_ref, MemRead_dut, 1) ||
          !same(MemWrite_ref, MemWrite_dut, 1) ||
          !same(ALUOp_ref, ALUOp_dut, 2) ||
          !same(Branch_ref, Branch_dut, 1) ||
          !same(JalrSel_ref, JalrSel_dut, 1) ||
          !same(RWSel_ref, RWSel_dut, 2)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin

for(i=0;i<128;i=i+1) begin Opcode=i; #2; check; end
repeat(400) begin Opcode=rng(); #2; check; end
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
