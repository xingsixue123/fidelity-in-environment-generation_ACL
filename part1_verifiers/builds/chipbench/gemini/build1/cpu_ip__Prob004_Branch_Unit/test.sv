`timescale 1 ps/1 ps

module tb();
    logic [8:0]  Cur_PC;
    logic [31:0] Imm, AluResult;
    logic        JalrSel, Branch;

    logic [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref;
    logic        PcSel_ref;
    logic [31:0] PC_Imm_dut, PC_Four_dut, BrPC_dut;
    logic        PcSel_dut;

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

    wire [96:0] ref_vec = {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref};
    wire [96:0] dut_vec = {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;

    task automatic apply_and_check(
        input logic [8:0]  pc,
        input logic [31:0] imm_v,
        input logic        jalr_v,
        input logic        br_v,
        input logic [31:0] alu_v
    );
        begin
            Cur_PC    = pc;
            Imm       = imm_v;
            JalrSel   = jalr_v;
            Branch    = br_v;
            AluResult = alu_v;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: PC=%h Imm=%h Jalr=%b Br=%b Alu=%h", $time, pc, imm_v, jalr_v, br_v, alu_v);
                errors++;
            end
            #5;
        end
    endtask

    logic [8:0]  pcs  [0:5];
    logic [31:0] imms [0:5];
    logic [31:0] alus [0:5];

    initial begin
        int i, j, k;
        pcs[0] = 9'h000; pcs[1] = 9'h004; pcs[2] = 9'h0FC; pcs[3] = 9'h100; pcs[4] = 9'h1FC; pcs[5] = 9'h1FF;
        imms[0] = 32'h0000_0000; imms[1] = 32'h0000_0008; imms[2] = 32'hFFFF_FFF8;
        imms[3] = 32'hFFFF_FE00; imms[4] = 32'h7FFF_FFFF; imms[5] = 32'h8000_0000;
        alus[0] = 32'h0000_0000; alus[1] = 32'h0000_0001; alus[2] = 32'h0000_0002;
        alus[3] = 32'h8000_0000; alus[4] = 32'hDEAD_BEE0; alus[5] = 32'hDEAD_BEE1;

        // Exhaustive control combos x corner values
        for (i = 0; i < 6; i++) begin
            for (j = 0; j < 6; j++) begin
                for (k = 0; k < 6; k++) begin
                    apply_and_check(pcs[i], imms[j], 1'b0, 1'b0, alus[k]);
                    apply_and_check(pcs[i], imms[j], 1'b0, 1'b1, alus[k]);
                    apply_and_check(pcs[i], imms[j], 1'b1, 1'b0, alus[k]);
                    apply_and_check(pcs[i], imms[j], 1'b1, 1'b1, alus[k]);
                end
            end
        end
        // Random stress
        for (i = 0; i < 500; i++) begin
            apply_and_check($urandom_range(0, 511), $urandom, $urandom_range(0, 1), $urandom_range(0, 1), $urandom);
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
