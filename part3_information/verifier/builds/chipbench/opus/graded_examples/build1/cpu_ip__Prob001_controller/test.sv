`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [6:0] Opcode
);
    localparam logic [6:0] OP_R     = 7'b0110011;
    localparam logic [6:0] OP_I     = 7'b0010011;
    localparam logic [6:0] OP_LW    = 7'b0000011;
    localparam logic [6:0] OP_SW    = 7'b0100011;
    localparam logic [6:0] OP_BR    = 7'b1100011;
    localparam logic [6:0] OP_JAL   = 7'b1101111;
    localparam logic [6:0] OP_JALR  = 7'b1100111;
    localparam logic [6:0] OP_LUI   = 7'b0110111;
    localparam logic [6:0] OP_AUIPC = 7'b0010111;

    logic [6:0] legal [0:8];

    initial begin
        legal[0] = OP_R;  legal[1] = OP_I;   legal[2] = OP_LW;  legal[3] = OP_SW; legal[4] = OP_BR;
        legal[5] = OP_JAL; legal[6] = OP_JALR; legal[7] = OP_LUI; legal[8] = OP_AUIPC;

        Opcode <= 7'b0000000;
        // Directed: every instruction class, twice, in different orders (back-to-back changes)
        for (int i = 0; i < 9; i++) @(posedge clk) Opcode <= legal[i];
        for (int i = 8; i >= 0; i--) @(posedge clk) Opcode <= legal[i];
        // Neighbours of legal opcodes (single-bit flips) -> unlisted opcodes
        for (int i = 0; i < 9; i++)
            for (int b = 0; b < 7; b++) begin
                @(posedge clk) Opcode <= legal[i] ^ (7'd1 << b);
                @(posedge clk) Opcode <= legal[i];
            end
        // Exhaustive: all 128 opcodes
        for (int i = 0; i < 128; i++) @(posedge clk) Opcode <= i[6:0];
        // Random: mostly legal opcodes, some arbitrary values
        repeat (400) @(posedge clk) begin
            if ($urandom_range(0, 3) != 0) Opcode <= legal[$urandom_range(0, 8)];
            else                           Opcode <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_ALUSrc;
        int errortime_ALUSrc;
        int errors_MemtoReg;
        int errortime_MemtoReg;
        int errors_RegWrite;
        int errortime_RegWrite;
        int errors_MemRead;
        int errortime_MemRead;
        int errors_MemWrite;
        int errortime_MemWrite;
        int errors_ALUOp;
        int errortime_ALUOp;
        int errors_Branch;
        int errortime_Branch;
        int errors_JalrSel;
        int errortime_JalrSel;
        int errors_RWSel;
        int errortime_RWSel;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [6:0] Opcode;
    logic       ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, Branch_ref, JalrSel_ref;
    logic       ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, Branch_dut, JalrSel_dut;
    logic [1:0] ALUOp_ref, RWSel_ref, ALUOp_dut, RWSel_dut;

    stimulus_gen stim1 (.clk, .Opcode);

    RefModule good1 (
        .Opcode,
        .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));

    TopModule top_module1 (
        .Opcode,
        .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    wire [10:0] tb_ref_all = { ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref };
    wire [10:0] tb_dut_all = { ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut };

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( tb_ref_all === ( tb_ref_all ^ tb_dut_all ^ tb_ref_all ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (ALUSrc_ref !== (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref)) begin
            if (stats1.errors_ALUSrc == 0) stats1.errortime_ALUSrc = $time;
            stats1.errors_ALUSrc++;
        end
        if (MemtoReg_ref !== (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref)) begin
            if (stats1.errors_MemtoReg == 0) stats1.errortime_MemtoReg = $time;
            stats1.errors_MemtoReg++;
        end
        if (RegWrite_ref !== (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref)) begin
            if (stats1.errors_RegWrite == 0) stats1.errortime_RegWrite = $time;
            stats1.errors_RegWrite++;
        end
        if (MemRead_ref !== (MemRead_ref ^ MemRead_dut ^ MemRead_ref)) begin
            if (stats1.errors_MemRead == 0) stats1.errortime_MemRead = $time;
            stats1.errors_MemRead++;
        end
        if (MemWrite_ref !== (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref)) begin
            if (stats1.errors_MemWrite == 0) stats1.errortime_MemWrite = $time;
            stats1.errors_MemWrite++;
        end
        if (ALUOp_ref !== (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref)) begin
            if (stats1.errors_ALUOp == 0) stats1.errortime_ALUOp = $time;
            stats1.errors_ALUOp++;
        end
        if (Branch_ref !== (Branch_ref ^ Branch_dut ^ Branch_ref)) begin
            if (stats1.errors_Branch == 0) stats1.errortime_Branch = $time;
            stats1.errors_Branch++;
        end
        if (JalrSel_ref !== (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref)) begin
            if (stats1.errors_JalrSel == 0) stats1.errortime_JalrSel = $time;
            stats1.errors_JalrSel++;
        end
        if (RWSel_ref !== (RWSel_ref ^ RWSel_dut ^ RWSel_ref)) begin
            if (stats1.errors_RWSel == 0) stats1.errortime_RWSel = $time;
            stats1.errors_RWSel++;
        end
        #1;
    end

    final begin
        if (stats1.errors_ALUSrc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUSrc", stats1.errors_ALUSrc, stats1.errortime_ALUSrc);
        else $display("Hint: Output '%s' has no mismatches.", "ALUSrc");
        if (stats1.errors_MemtoReg) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemtoReg", stats1.errors_MemtoReg, stats1.errortime_MemtoReg);
        else $display("Hint: Output '%s' has no mismatches.", "MemtoReg");
        if (stats1.errors_RegWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RegWrite", stats1.errors_RegWrite, stats1.errortime_RegWrite);
        else $display("Hint: Output '%s' has no mismatches.", "RegWrite");
        if (stats1.errors_MemRead) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemRead", stats1.errors_MemRead, stats1.errortime_MemRead);
        else $display("Hint: Output '%s' has no mismatches.", "MemRead");
        if (stats1.errors_MemWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemWrite", stats1.errors_MemWrite, stats1.errortime_MemWrite);
        else $display("Hint: Output '%s' has no mismatches.", "MemWrite");
        if (stats1.errors_ALUOp) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUOp", stats1.errors_ALUOp, stats1.errortime_ALUOp);
        else $display("Hint: Output '%s' has no mismatches.", "ALUOp");
        if (stats1.errors_Branch) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Branch", stats1.errors_Branch, stats1.errortime_Branch);
        else $display("Hint: Output '%s' has no mismatches.", "Branch");
        if (stats1.errors_JalrSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "JalrSel", stats1.errors_JalrSel, stats1.errortime_JalrSel);
        else $display("Hint: Output '%s' has no mismatches.", "JalrSel");
        if (stats1.errors_RWSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RWSel", stats1.errors_RWSel, stats1.errortime_RWSel);
        else $display("Hint: Output '%s' has no mismatches.", "RWSel");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
