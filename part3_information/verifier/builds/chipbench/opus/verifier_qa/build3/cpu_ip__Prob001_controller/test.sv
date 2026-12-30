`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [6:0] Opcode
);
    initial begin

        logic [6:0] ops [0:8];
        ops[0] = 7'b0110011; ops[1] = 7'b0010011; ops[2] = 7'b0000011;
        ops[3] = 7'b0100011; ops[4] = 7'b1100011; ops[5] = 7'b1101111;
        ops[6] = 7'b1100111; ops[7] = 7'b0110111; ops[8] = 7'b0010111;
        Opcode <= 7'd0;
        // every opcode value
        for (int i = 0; i < 128; i++) begin
            @(posedge clk); Opcode <= i[6:0];
        end
        // the nine instruction classes (and their one-bit neighbours) in random order
        repeat (300) begin
            @(posedge clk);
            case ($urandom % 4)
                0, 1: Opcode <= ops[$urandom % 9];
                2:    Opcode <= ops[$urandom % 9] ^ (7'd1 << ($urandom % 7));
                default: Opcode <= $urandom;
            endcase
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

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [6:0] Opcode;
    logic ALUSrc_ref;
    logic ALUSrc_dut;
    logic MemtoReg_ref;
    logic MemtoReg_dut;
    logic RegWrite_ref;
    logic RegWrite_dut;
    logic MemRead_ref;
    logic MemRead_dut;
    logic MemWrite_ref;
    logic MemWrite_dut;
    logic [1:0] ALUOp_ref;
    logic [1:0] ALUOp_dut;
    logic Branch_ref;
    logic Branch_dut;
    logic JalrSel_ref;
    logic JalrSel_dut;
    logic [1:0] RWSel_ref;
    logic [1:0] RWSel_dut;

    wire match_ALUSrc = (ALUSrc_ref === (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref));
    wire match_MemtoReg = (MemtoReg_ref === (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref));
    wire match_RegWrite = (RegWrite_ref === (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref));
    wire match_MemRead = (MemRead_ref === (MemRead_ref ^ MemRead_dut ^ MemRead_ref));
    wire match_MemWrite = (MemWrite_ref === (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref));
    wire match_ALUOp = (ALUOp_ref === (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref));
    wire match_Branch = (Branch_ref === (Branch_ref ^ Branch_dut ^ Branch_ref));
    wire match_JalrSel = (JalrSel_ref === (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref));
    wire match_RWSel = (RWSel_ref === (RWSel_ref ^ RWSel_dut ^ RWSel_ref));
    wire tb_match = match_ALUSrc & match_MemtoReg & match_RegWrite & match_MemRead & match_MemWrite & match_ALUOp & match_Branch & match_JalrSel & match_RWSel;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .Opcode );

    RefModule good1 (
        .Opcode,
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref) );

    TopModule top_module1 (
        .Opcode,
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_ALUSrc) begin
            if (stats1.errors_ALUSrc == 0) stats1.errortime_ALUSrc = $time;
            stats1.errors_ALUSrc = stats1.errors_ALUSrc + 1'b1;
        end
        if (!match_MemtoReg) begin
            if (stats1.errors_MemtoReg == 0) stats1.errortime_MemtoReg = $time;
            stats1.errors_MemtoReg = stats1.errors_MemtoReg + 1'b1;
        end
        if (!match_RegWrite) begin
            if (stats1.errors_RegWrite == 0) stats1.errortime_RegWrite = $time;
            stats1.errors_RegWrite = stats1.errors_RegWrite + 1'b1;
        end
        if (!match_MemRead) begin
            if (stats1.errors_MemRead == 0) stats1.errortime_MemRead = $time;
            stats1.errors_MemRead = stats1.errors_MemRead + 1'b1;
        end
        if (!match_MemWrite) begin
            if (stats1.errors_MemWrite == 0) stats1.errortime_MemWrite = $time;
            stats1.errors_MemWrite = stats1.errors_MemWrite + 1'b1;
        end
        if (!match_ALUOp) begin
            if (stats1.errors_ALUOp == 0) stats1.errortime_ALUOp = $time;
            stats1.errors_ALUOp = stats1.errors_ALUOp + 1'b1;
        end
        if (!match_Branch) begin
            if (stats1.errors_Branch == 0) stats1.errortime_Branch = $time;
            stats1.errors_Branch = stats1.errors_Branch + 1'b1;
        end
        if (!match_JalrSel) begin
            if (stats1.errors_JalrSel == 0) stats1.errortime_JalrSel = $time;
            stats1.errors_JalrSel = stats1.errors_JalrSel + 1'b1;
        end
        if (!match_RWSel) begin
            if (stats1.errors_RWSel == 0) stats1.errortime_RWSel = $time;
            stats1.errors_RWSel = stats1.errors_RWSel + 1'b1;
        end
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

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
