`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_PC_Imm = 0,  errortime_PC_Imm = 0;
    int errors_PC_Four = 0, errortime_PC_Four = 0;
    int errors_BrPC = 0,    errortime_BrPC = 0;
    int errors_PcSel = 0,   errortime_PcSel = 0;
    int shown = 0;

    logic [8:0]  Cur_PC;
    logic [31:0] Imm;
    logic        JalrSel;
    logic        Branch;
    logic [31:0] AluResult;
    wire  [31:0] PC_Imm_ref,  PC_Imm_dut;
    wire  [31:0] PC_Four_ref, PC_Four_dut;
    wire  [31:0] BrPC_ref,    BrPC_dut;
    wire         PcSel_ref,   PcSel_dut;

    RefModule good1 (
        .Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref) );

    TopModule top_module1 (
        .Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut) );

    task automatic check();
        bit err;
        err = 0;
        samples++;
        if (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref)) begin
            if (errors_PC_Imm == 0) errortime_PC_Imm = $time; errors_PC_Imm++; err = 1; end
        if (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref)) begin
            if (errors_PC_Four == 0) errortime_PC_Four = $time; errors_PC_Four++; err = 1; end
        if (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref)) begin
            if (errors_BrPC == 0) errortime_BrPC = $time; errors_BrPC++; err = 1; end
        if (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref)) begin
            if (errors_PcSel == 0) errortime_PcSel = $time; errors_PcSel++; err = 1; end
        if (err) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: Cur_PC=%h Imm=%h JalrSel=%b Branch=%b AluResult=%h | ref PC_Imm=%h PC_Four=%h BrPC=%h PcSel=%b | dut PC_Imm=%h PC_Four=%h BrPC=%h PcSel=%b",
                         $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
                         PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref, PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [8:0] pc, input logic [31:0] imm, input logic jalr,
                         input logic br, input logic [31:0] alu);
        Cur_PC = pc; Imm = imm; JalrSel = jalr; Branch = br; AluResult = alu;
        #5 check();
        #5;
    endtask

    logic [31:0] corner [0:9];
    initial begin
        corner[0] = 32'h0000_0000; corner[1] = 32'h0000_0001; corner[2] = 32'hFFFF_FFFF;
        corner[3] = 32'hFFFF_FFFC; corner[4] = 32'h7FFF_FFFF; corner[5] = 32'h8000_0000;
        corner[6] = 32'hFFFF_FE01; corner[7] = 32'h0000_0004; corner[8] = 32'hFFFF_F000;
        corner[9] = 32'h0000_0FFE;
    end

    logic [31:0] imm, alu;
    logic [8:0]  pc;
    initial begin
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        #10;
        // every control combination {JalrSel, Branch, AluResult[0]} with corner PCs / immediates
        for (int c = 0; c < 8; c++)
            for (int i = 0; i < 10; i++)
                for (int k = 0; k < 4; k++) begin
                    pc  = (k == 0) ? 9'h000 : (k == 1) ? 9'h1FF : (k == 2) ? 9'h0FC : $urandom;
                    alu = ($urandom & 32'hFFFF_FFFE) | c[0];
                    apply(pc, corner[i], c[2], c[1], alu);
                    apply(pc, corner[i], c[2], c[1], corner[i] & 32'hFFFF_FFFE | c[0]);
                end
        // every Cur_PC value (zero extension, +4 carry out of bit 8), random immediates/controls
        for (int p = 0; p < 512; p++) begin
            apply(p[8:0], $urandom, $urandom_range(0, 1), $urandom_range(0, 1), $urandom);
            apply(p[8:0], 32'hFFFF_FFFF - p + $urandom_range(0, 1), 1'b0, 1'b1, 32'h1);   // PC_Imm wraps to 0/-1
        end
        // random vectors, biased so each control path is exercised often
        repeat (4000) begin
            imm = $urandom;
            if ($urandom_range(0, 3) == 0) imm = {{20{imm[11]}}, imm[11:0]};   // typical sign-extended imm
            alu = $urandom;
            if ($urandom_range(0, 3) == 0) alu = alu & 32'h1;                   // comparison-style result
            apply($urandom, imm, $urandom_range(0, 3) == 0, $urandom_range(0, 1), alu);
        end
        #1 $finish;
    end

    final begin
        if (errors_PC_Imm)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", errors_PC_Imm, errortime_PC_Imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (errors_PC_Four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", errors_PC_Four, errortime_PC_Four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (errors_BrPC)    $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", errors_BrPC, errortime_BrPC);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (errors_PcSel)   $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", errors_PcSel, errortime_PcSel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
