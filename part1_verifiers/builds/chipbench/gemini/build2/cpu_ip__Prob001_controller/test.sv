`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [6:0] Opcode;
    logic       check_all;

    wire       ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, Branch_ref, JalrSel_ref;
    wire [1:0] ALUOp_ref, RWSel_ref;
    wire       ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, Branch_dut, JalrSel_dut;
    wire [1:0] ALUOp_dut, RWSel_dut;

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

    wire tb_match_all    = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));
    wire tb_match_alusrc = (ALUSrc_ref === (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref));
    wire tb_match        = check_all ? tb_match_all : tb_match_alusrc;

    reg [6:0] VALID_OPS [0:8];

    integer i, j, seed;
    logic [6:0] op_val;
    bit is_valid;

    initial begin
        VALID_OPS[0] = 7'b0110011; // R-type
        VALID_OPS[1] = 7'b0010011; // I-type
        VALID_OPS[2] = 7'b0000011; // LW
        VALID_OPS[3] = 7'b0100011; // SW
        VALID_OPS[4] = 7'b1100011; // BR
        VALID_OPS[5] = 7'b1101111; // JAL
        VALID_OPS[6] = 7'b1100111; // JALR
        VALID_OPS[7] = 7'b0110111; // LUI
        VALID_OPS[8] = 7'b0010111; // AUIPC
        seed = 32'h1357_2468;
        Opcode = VALID_OPS[0];
        check_all = 1'b1;

        // Direct test of every valid opcode and all pairwise transitions
        for (i = 0; i < 9; i = i + 1) begin
            for (j = 0; j < 9; j = j + 1) begin
                @(posedge clk);
                Opcode    <= VALID_OPS[i];
                check_all <= 1'b1;
                @(posedge clk);
                Opcode    <= VALID_OPS[j];
                check_all <= 1'b1;
            end
        end

        // Sweep all 128 possible 7-bit opcodes:
        // check all outputs for valid RV32I opcodes, and ALUSrc==0 for all others
        for (i = 0; i < 128; i = i + 1) begin
            op_val = i[6:0];
            is_valid = 1'b0;
            for (j = 0; j < 9; j = j + 1) begin
                if (op_val == VALID_OPS[j]) is_valid = 1'b1;
            end
            @(posedge clk);
            Opcode    <= op_val;
            check_all <= is_valid;
        end

        // Randomized stress over valid opcodes
        repeat (200) begin
            @(posedge clk);
            Opcode    <= VALID_OPS[($unsigned($random(seed))) % 9];
            check_all <= 1'b1;
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
