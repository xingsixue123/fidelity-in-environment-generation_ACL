`timescale 1 ps/1 ps

// Combinational branch unit: all four (JalrSel, Branch) combinations x AluResult[0] in {0,1},
// corner PCs (0, 0x0FF, 0x100, 0x1FF, ...) and immediates (0, +-1, +-4, INT_MIN, INT_MAX, 0xFFFFFE01 ...)
// that exercise 32-bit wrap-around and the zero-extension of Cur_PC, then random vectors.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [8:0]  Cur_PC;
    logic [31:0] Imm, AluResult;
    logic        JalrSel, Branch;
    wire  [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref, PC_Imm_dut, PC_Four_dut, BrPC_dut;
    wire         PcSel_ref, PcSel_dut;

    RefModule good1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
    TopModule top_module1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_imm = 0, errt_imm = 0, err_four = 0, errt_four = 0, err_br = 0, errt_br = 0, err_sel = 0, errt_sel = 0;
    integer seed = 12345;

    task automatic check();
        bit b1, b2, b3, b4;
        b1 = (PC_Imm_ref  !== PC_Imm_dut);
        b2 = (PC_Four_ref !== PC_Four_dut);
        b3 = (BrPC_ref    !== BrPC_dut);
        b4 = (PcSel_ref   !== PcSel_dut);
        samples++;
        if (b1 | b2 | b3 | b4) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (b1) begin if (err_imm == 0) errt_imm = $time; err_imm++; end
        if (b2) begin if (err_four == 0) errt_four = $time; err_four++; end
        if (b3) begin if (err_br == 0) errt_br = $time; err_br++; end
        if (b4) begin if (err_sel == 0) errt_sel = $time; err_sel++; end
    endtask

    task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
        Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
        #5 check();
        #5;
    endtask

    logic [8:0]  pcs[6];
    logic [31:0] imms[10];
    logic [31:0] alus[6];
    initial begin
        pcs[0] = 9'h000; pcs[1] = 9'h0FF; pcs[2] = 9'h100; pcs[3] = 9'h1FF; pcs[4] = 9'h1FC; pcs[5] = 9'h0A4;
        imms[0] = 32'h0000_0000; imms[1] = 32'h0000_0004; imms[2] = 32'hFFFF_FFFC; imms[3] = 32'hFFFF_FFFF;
        imms[4] = 32'h8000_0000; imms[5] = 32'h7FFF_FFFF; imms[6] = 32'hFFFF_FE01; imms[7] = 32'hFFFF_FE00;
        imms[8] = 32'h0000_0100; imms[9] = 32'hFFFF_F000;
        alus[0] = 32'h0000_0000; alus[1] = 32'h0000_0001; alus[2] = 32'hFFFF_FFFF; alus[3] = 32'hFFFF_FFFE;
        alus[4] = 32'h8000_0001; alus[5] = 32'h0000_0400;
    end

    initial begin
        #1;
        for (int i = 0; i < 6; i++)
            for (int k = 0; k < 10; k++)
                for (int c = 0; c < 4; c++)
                    for (int a = 0; a < 6; a++)
                        apply(pcs[i], imms[k], c[1], c[0], alus[a]);
        repeat (5000) begin
            logic [31:0] imm, alu;
            imm = $random(seed);
            case ($unsigned($random(seed)) % 4)
                0: imm = $signed(imm) >>> 20;          // small signed immediate
                1: imm = -({23'd0, imm[8:0]});          // negative, may cross zero
                default: ;
            endcase
            alu = $random(seed);
            apply($random(seed), imm, $random(seed), $random(seed), alu);
        end
        #1 $finish;
    end

    final begin
        if (err_imm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", err_imm, errt_imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (err_four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", err_four, errt_four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (err_br) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", err_br, errt_br);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (err_sel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", err_sel, errt_sel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
