`timescale 1ns/1ps
module tb;
logic [6:0] Opcode = 0;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;

logic clk = 0;
integer errors = 0, samples = 0;
integer i, j, k;
reg [31:0] random_state = 32'h19ac70e5;
function automatic [31:0] rnd;
    begin
        random_state = random_state ^ (random_state << 13);
        random_state = random_state ^ (random_state >> 17);
        random_state = random_state ^ (random_state << 5);
        rnd = random_state;
    end
endfunction
// Only X bits in the reference are don't-care; Z is compared exactly.
function automatic outputs_match(input [255:0] expected, actual, input integer bits);
    integer b;
    begin
        outputs_match = 1;
        for (b=0; b<bits; b=b+1)
            if (expected[b] !== 1'bx && expected[b] !== actual[b]) outputs_match = 0;
    end
endfunction
task check;
    reg bad;
    begin
        bad = 0;
    if ((1) && !outputs_match(ALUSrc_ref, ALUSrc_dut, 1)) bad = 1;
    if ((1) && !outputs_match(MemtoReg_ref, MemtoReg_dut, 1)) bad = 1;
    if ((1) && !outputs_match(RegWrite_ref, RegWrite_dut, 1)) bad = 1;
    if ((1) && !outputs_match(MemRead_ref, MemRead_dut, 1)) bad = 1;
    if ((1) && !outputs_match(MemWrite_ref, MemWrite_dut, 1)) bad = 1;
    if ((1) && !outputs_match(ALUOp_ref, ALUOp_dut, 2)) bad = 1;
    if ((1) && !outputs_match(Branch_ref, Branch_dut, 1)) bad = 1;
    if ((1) && !outputs_match(JalrSel_ref, JalrSel_dut, 1)) bad = 1;
    if ((1) && !outputs_match(RWSel_ref, RWSel_dut, 2)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
TopModule candidate(.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));


initial begin


for(i=0;i<128;i=i+1) begin Opcode=i; #2; check; end
    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
