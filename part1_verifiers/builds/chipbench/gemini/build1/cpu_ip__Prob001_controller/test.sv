`timescale 1 ps/1 ps

module tb();
    logic [6:0] Opcode;

    logic       ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, Branch_ref, JalrSel_ref;
    logic [1:0] ALUOp_ref, RWSel_ref;
    logic       ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, Branch_dut, JalrSel_dut;
    logic [1:0] ALUOp_dut, RWSel_dut;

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

    wire [10:0] ref_vec = {ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref};
    wire [10:0] dut_vec = {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;

    logic [6:0] OPCODES [0:8];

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
        int i, j;
        OPCODES[0] = 7'b0110011; // R-type
        OPCODES[1] = 7'b0010011; // I-type
        OPCODES[2] = 7'b0000011; // LW
        OPCODES[3] = 7'b0100011; // SW
        OPCODES[4] = 7'b1100011; // BR
        OPCODES[5] = 7'b1101111; // JAL
        OPCODES[6] = 7'b1100111; // JALR
        OPCODES[7] = 7'b0110111; // LUI
        OPCODES[8] = 7'b0010111; // AUIPC
        // Test every valid opcode and every ordered pair of transitions (detects latches/statefulness)
        for (i = 0; i < 9; i++) begin
            apply_and_check(OPCODES[i]);
        end
        for (i = 0; i < 9; i++) begin
            for (j = 0; j < 9; j++) begin
                apply_and_check(OPCODES[i]);
                apply_and_check(OPCODES[j]);
            end
        end
        // Randomized sequence over valid opcodes
        for (i = 0; i < 100; i++) begin
            apply_and_check(OPCODES[$urandom_range(0, 8)]);
        end
        $finish;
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
