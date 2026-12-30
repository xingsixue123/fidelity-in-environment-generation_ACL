`timescale 1ns/1ps
module tb;
logic [6:0] Opcode = 0;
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
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
TopModule dut(.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(1, ALUSrc_ref, ALUSrc_dut)) || (!same(1, MemtoReg_ref, MemtoReg_dut)) || (!same(1, RegWrite_ref, RegWrite_dut)) || (!same(1, MemRead_ref, MemRead_dut)) || (!same(1, MemWrite_ref, MemWrite_dut)) || (!same(2, ALUOp_ref, ALUOp_dut)) || (!same(1, Branch_ref, Branch_dut)) || (!same(1, JalrSel_ref, JalrSel_dut)) || (!same(2, RWSel_ref, RWSel_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    for(i=0;i<128;i=i+1) begin Opcode=i; step; end repeat(300) begin Opcode=random_word(); step; end
    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

