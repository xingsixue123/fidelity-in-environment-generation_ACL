`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [6:0] Opcode = 0;
        wire  ref_ALUSrc;
    wire  dut_ALUSrc;
    wire  ref_MemtoReg;
    wire  dut_MemtoReg;
    wire  ref_RegWrite;
    wire  dut_RegWrite;
    wire  ref_MemRead;
    wire  dut_MemRead;
    wire  ref_MemWrite;
    wire  dut_MemWrite;
    wire [1:0] ref_ALUOp;
    wire [1:0] dut_ALUOp;
    wire  ref_Branch;
    wire  dut_Branch;
    wire  ref_JalrSel;
    wire  dut_JalrSel;
    wire [1:0] ref_RWSel;
    wire [1:0] dut_RWSel;

        RefModule ref_i (
            .Opcode(Opcode),
        .ALUSrc(ref_ALUSrc),
        .MemtoReg(ref_MemtoReg),
        .RegWrite(ref_RegWrite),
        .MemRead(ref_MemRead),
        .MemWrite(ref_MemWrite),
        .ALUOp(ref_ALUOp),
        .Branch(ref_Branch),
        .JalrSel(ref_JalrSel),
        .RWSel(ref_RWSel)
        );

        TopModule dut_i (
            .Opcode(Opcode),
        .ALUSrc(dut_ALUSrc),
        .MemtoReg(dut_MemtoReg),
        .RegWrite(dut_RegWrite),
        .MemRead(dut_MemRead),
        .MemWrite(dut_MemWrite),
        .ALUOp(dut_ALUOp),
        .Branch(dut_Branch),
        .JalrSel(dut_JalrSel),
        .RWSel(dut_RWSel)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_ALUSrc === 1'bx) && ref_ALUSrc !== dut_ALUSrc) stats_errors = stats_errors + 1;
        if (!(ref_MemtoReg === 1'bx) && ref_MemtoReg !== dut_MemtoReg) stats_errors = stats_errors + 1;
        if (!(ref_RegWrite === 1'bx) && ref_RegWrite !== dut_RegWrite) stats_errors = stats_errors + 1;
        if (!(ref_MemRead === 1'bx) && ref_MemRead !== dut_MemRead) stats_errors = stats_errors + 1;
        if (!(ref_MemWrite === 1'bx) && ref_MemWrite !== dut_MemWrite) stats_errors = stats_errors + 1;
        if (!(ref_ALUOp === 2'hx) && ref_ALUOp !== dut_ALUOp) stats_errors = stats_errors + 1;
        if (!(ref_Branch === 1'bx) && ref_Branch !== dut_Branch) stats_errors = stats_errors + 1;
        if (!(ref_JalrSel === 1'bx) && ref_JalrSel !== dut_JalrSel) stats_errors = stats_errors + 1;
        if (!(ref_RWSel === 2'hx) && ref_RWSel !== dut_RWSel) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin
        #10 Opcode = $urandom;
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
