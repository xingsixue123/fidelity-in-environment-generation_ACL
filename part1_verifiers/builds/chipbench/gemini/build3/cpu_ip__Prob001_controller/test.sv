`timescale 1ps/1ps

module tb;

    logic [6:0] Opcode;

    wire       ALUSrc_ref,   ALUSrc_dut;
    wire       MemtoReg_ref, MemtoReg_dut;
    wire       RegWrite_ref, RegWrite_dut;
    wire       MemRead_ref,  MemRead_dut;
    wire       MemWrite_ref, MemWrite_dut;
    wire [1:0] ALUOp_ref,    ALUOp_dut;
    wire       Branch_ref,   Branch_dut;
    wire       JalrSel_ref,  JalrSel_dut;
    wire [1:0] RWSel_ref,    RWSel_dut;

    RefModule good1 (
        .Opcode   (Opcode),
        .ALUSrc   (ALUSrc_ref),
        .MemtoReg (MemtoReg_ref),
        .RegWrite (RegWrite_ref),
        .MemRead  (MemRead_ref),
        .MemWrite (MemWrite_ref),
        .ALUOp    (ALUOp_ref),
        .Branch   (Branch_ref),
        .JalrSel  (JalrSel_ref),
        .RWSel    (RWSel_ref)
    );

    TopModule top_module1 (
        .Opcode   (Opcode),
        .ALUSrc   (ALUSrc_dut),
        .MemtoReg (MemtoReg_dut),
        .RegWrite (RegWrite_dut),
        .MemRead  (MemRead_dut),
        .MemWrite (MemWrite_dut),
        .ALUOp    (ALUOp_dut),
        .Branch   (Branch_dut),
        .JalrSel  (JalrSel_dut),
        .RWSel    (RWSel_dut)
    );

    int errors = 0;
    int samples = 0;

    wire [10:0] ref_vec = {ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref};
    wire [10:0] dut_vec = {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    logic [6:0] valid_opcodes [0:8];
    integer i, j, seed;

    task automatic apply_and_check(input logic [6:0] op);
        begin
            Opcode = op;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: Opcode=%b ref=%b dut=%b", $time, Opcode, ref_vec, dut_vec);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        valid_opcodes[0] = 7'b0110011; // R-type
        valid_opcodes[1] = 7'b0010011; // I-type
        valid_opcodes[2] = 7'b0000011; // LW
        valid_opcodes[3] = 7'b0100011; // SW
        valid_opcodes[4] = 7'b1100011; // BR
        valid_opcodes[5] = 7'b1101111; // JAL
        valid_opcodes[6] = 7'b1100111; // JALR
        valid_opcodes[7] = 7'b0110111; // LUI
        valid_opcodes[8] = 7'b0010111; // AUIPC

        // Single pass over all 9 valid RISC-V opcodes
        for (i = 0; i < 9; i = i + 1) begin
            apply_and_check(valid_opcodes[i]);
        end

        // All ordered pair transitions (catches latches / statefulness)
        for (i = 0; i < 9; i = i + 1) begin
            for (j = 0; j < 9; j = j + 1) begin
                apply_and_check(valid_opcodes[i]);
                apply_and_check(valid_opcodes[j]);
            end
        end

        // Random sequence of valid opcodes
        seed = 32'h1357_2468;
        for (i = 0; i < 100; i = i + 1) begin
            j = ({$random(seed)} % 9);
            apply_and_check(valid_opcodes[j]);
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
