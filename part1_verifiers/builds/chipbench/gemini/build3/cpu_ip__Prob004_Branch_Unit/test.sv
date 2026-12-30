`timescale 1ps/1ps

module tb;

    logic [8:0]  Cur_PC;
    logic [31:0] Imm;
    logic        JalrSel;
    logic        Branch;
    logic [31:0] AluResult;

    wire [31:0] PC_Imm_ref,  PC_Imm_dut;
    wire [31:0] PC_Four_ref, PC_Four_dut;
    wire [31:0] BrPC_ref,    BrPC_dut;
    wire        PcSel_ref,   PcSel_dut;

    RefModule good1 (
        .Cur_PC    (Cur_PC),
        .Imm       (Imm),
        .JalrSel   (JalrSel),
        .Branch    (Branch),
        .AluResult (AluResult),
        .PC_Imm    (PC_Imm_ref),
        .PC_Four   (PC_Four_ref),
        .BrPC      (BrPC_ref),
        .PcSel     (PcSel_ref)
    );

    TopModule top_module1 (
        .Cur_PC    (Cur_PC),
        .Imm       (Imm),
        .JalrSel   (JalrSel),
        .Branch    (Branch),
        .AluResult (AluResult),
        .PC_Imm    (PC_Imm_dut),
        .PC_Four   (PC_Four_dut),
        .BrPC      (BrPC_dut),
        .PcSel     (PcSel_dut)
    );

    int errors = 0;
    int samples = 0;

    wire [96:0] ref_vec = {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref};
    wire [96:0] dut_vec = {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer i, j, k, seed;
    logic [8:0]  pc_vals  [0:5];
    logic [31:0] imm_vals [0:5];
    logic [31:0] alu_vals [0:5];

    task automatic apply_and_check(
        input logic [8:0]  pc,
        input logic [31:0] imm,
        input logic        jalr,
        input logic        br,
        input logic [31:0] alu
    );
        begin
            Cur_PC    = pc;
            Imm       = imm;
            JalrSel   = jalr;
            Branch    = br;
            AluResult = alu;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: PC=%h Imm=%h Jalr=%b Br=%b Alu=%h | ref=(%h,%h,%h,%b) dut=(%h,%h,%h,%b)",
                             $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
                             PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref,
                             PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        pc_vals[0]  = 9'h000;
        pc_vals[1]  = 9'h004;
        pc_vals[2]  = 9'h0FC;
        pc_vals[3]  = 9'h100; // MSB of 9-bit Cur_PC is 1 (checks zero-ext vs sign-ext)
        pc_vals[4]  = 9'h1FC; // Cur_PC + 4 overflows 9 bits -> 32'h0000_0200
        pc_vals[5]  = 9'h1FF;

        imm_vals[0] = 32'h0000_0000;
        imm_vals[1] = 32'h0000_0010;
        imm_vals[2] = 32'hFFFF_FFFC; // -4
        imm_vals[3] = 32'hFFFF_FE00; // -512
        imm_vals[4] = 32'h7FFF_FFFF;
        imm_vals[5] = 32'h8000_0000;

        alu_vals[0] = 32'h0000_0000; // bit 0 = 0
        alu_vals[1] = 32'h0000_0001; // bit 0 = 1
        alu_vals[2] = 32'h0000_0002; // nonzero, bit 0 = 0 (catches |AluResult)
        alu_vals[3] = 32'hDEAD_BEE0; // nonzero, bit 0 = 0
        alu_vals[4] = 32'hDEAD_BEE1; // nonzero, bit 0 = 1
        alu_vals[5] = 32'hFFFF_FFFE; // all 1s except bit 0

        for (i = 0; i < 6; i = i + 1) begin
            for (j = 0; j < 6; j = j + 1) begin
                for (k = 0; k < 4; k = k + 1) begin
                    apply_and_check(pc_vals[i], imm_vals[j], k[1], k[0], alu_vals[(i + j) % 6]);
                end
            end
        end

        // Explicitly test all 4 control combos across all 6 AluResult patterns
        for (i = 0; i < 6; i = i + 1) begin
            for (k = 0; k < 4; k = k + 1) begin
                apply_and_check(9'h184, 32'hFFFF_FFE0, k[1], k[0], alu_vals[i]);
            end
        end

        // Randomized stress
        seed = 32'hCAFE_1234;
        for (i = 0; i < 500; i = i + 1) begin
            apply_and_check($random(seed), $random(seed), $random(seed), $random(seed), $random(seed));
        end

        #1 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
