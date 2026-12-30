`timescale 1 ps/1 ps

// Combinational branch unit: all JalrSel/Branch/AluResult[0] combinations with random and corner
// values (Cur_PC = 0 / 511, negative immediates, AluResult with bit 0 clear but other bits set).
module tb();
    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    wire [31:0] PC_Imm_ref, PC_Imm_dut;
    wire [31:0] PC_Four_ref, PC_Four_dut;
    wire [31:0] BrPC_ref, BrPC_dut;
    wire PcSel_ref, PcSel_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
    TopModule top_module1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    int errors = 0, samples = 0;
    int errc[4]; int errt[4];
    bit chk_en = 0;
    bit en_PC_Imm = 1;
    bit en_PC_Four = 1;
    bit en_BrPC = 1;
    bit en_PcSel = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_PC_Imm && PC_Imm_ref !== 'x && PC_Imm_ref !== PC_Imm_dut) note(0, bad);
            if (en_PC_Four && PC_Four_ref !== 'x && PC_Four_ref !== PC_Four_dut) note(1, bad);
            if (en_BrPC && BrPC_ref !== 'x && BrPC_ref !== BrPC_dut) note(2, bad);
            if (en_PcSel && PcSel_ref !== 'x && PcSel_ref !== PcSel_dut) note(3, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        @(negedge clk); chk_en = 1;
        repeat (3000) begin
            JalrSel = $urandom_range(0, 1); Branch = $urandom_range(0, 1);
            case ($urandom_range(0, 3))
                0: Cur_PC = 9'd0; 1: Cur_PC = 9'h1FF; default: Cur_PC = $urandom_range(0, 511);
            endcase
            case ($urandom_range(0, 4))
                0: Imm = 32'hFFFFFFFF - $urandom_range(0, 600);   // small negative
                1: Imm = $urandom_range(0, 600);
                2: Imm = 32'h80000000 | $urandom;
                3: Imm = 32'hFFFFFFFC;
                default: Imm = $urandom;
            endcase
            AluResult = $urandom;
            if ($urandom_range(0, 1)) AluResult[0] = 1'b0; else AluResult[0] = 1'b1;
            if ($urandom_range(0, 7) == 0) AluResult = 32'd1;
            if ($urandom_range(0, 7) == 0) AluResult = 32'hFFFFFFFE;
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (errc[3]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", errc[3], errt[3]);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
