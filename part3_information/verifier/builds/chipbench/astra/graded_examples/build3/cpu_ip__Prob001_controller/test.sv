`timescale 1ns/1ps
module tb;
reg [6:0] Opcode;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;
RefModule reference(
    .Opcode(Opcode),
    .ALUSrc(ALUSrc_ref),
    .MemtoReg(MemtoReg_ref),
    .RegWrite(RegWrite_ref),
    .MemRead(MemRead_ref),
    .MemWrite(MemWrite_ref),
    .ALUOp(ALUOp_ref),
    .Branch(Branch_ref),
    .JalrSel(JalrSel_ref),
    .RWSel(RWSel_ref)
);
TopModule candidate(
    .Opcode(Opcode),
    .ALUSrc(ALUSrc_dut),
    .MemtoReg(MemtoReg_dut),
    .RegWrite(RegWrite_dut),
    .MemRead(MemRead_dut),
    .MemWrite(MemWrite_dut),
    .ALUOp(ALUOp_dut),
    .Branch(Branch_dut),
    .JalrSel(JalrSel_dut),
    .RWSel(RWSel_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((ALUSrc_dut !== ALUSrc_ref) ||
        (MemtoReg_dut !== MemtoReg_ref) ||
        (RegWrite_dut !== RegWrite_ref) ||
        (MemRead_dut !== MemRead_ref) ||
        (MemWrite_dut !== MemWrite_ref) ||
        (ALUOp_dut !== ALUOp_ref) ||
        (Branch_dut !== Branch_ref) ||
        (JalrSel_dut !== JalrSel_ref) ||
        (RWSel_dut !== RWSel_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  Opcode=0;
 #1;

for(i=0;i<512;i=i+1) begin Opcode=(i<128)?i:rnd(); #2; check(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
