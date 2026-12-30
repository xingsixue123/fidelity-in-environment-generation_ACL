`timescale 1ns/1ps
module tb;
reg [7-1:0] Opcode = '0;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [2-1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [2-1:0] RWSel_ref, RWSel_dut;
RefModule reference (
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
TopModule candidate (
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
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if ((ALUSrc_dut !== ALUSrc_ref) ||
 ((Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) &&
 ({MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,ALUOp_dut,Branch_dut,JalrSel_dut,RWSel_dut} !== {MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,ALUOp_ref,Branch_ref,JalrSel_ref,RWSel_ref}))) begin errors=errors+1; end
        end
    end
endtask

initial begin
enabled=1;
for(i=0;i<128;i=i+1) begin Opcode=i; #1; check(); end
for(i=0;i<300;i=i+1) begin Opcode=rnd(0); #1; check(); end
done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
