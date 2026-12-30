`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [8:0] Cur_PC;
    reg  [31:0] Imm;
    reg  JalrSel;
    reg  Branch;
    reg  [31:0] AluResult;
    wire [31:0] PC_Imm_ref;
    wire [31:0] PC_Imm_dut;
    wire [31:0] PC_Four_ref;
    wire [31:0] PC_Four_dut;
    wire [31:0] BrPC_ref;
    wire [31:0] BrPC_dut;
    wire PcSel_ref;
    wire PcSel_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_PC_Imm = 0, errt_PC_Imm = 0;
    reg en_PC_Imm = 1'b1;     // per-output compare enable
    integer err_PC_Four = 0, errt_PC_Four = 0;
    reg en_PC_Four = 1'b1;     // per-output compare enable
    integer err_BrPC = 0, errt_BrPC = 0;
    reg en_BrPC = 1'b1;     // per-output compare enable
    integer err_PcSel = 0, errt_PcSel = 0;
    reg en_PcSel = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
    TopModule top_module1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_PC_Imm && (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref))) begin
                    if (err_PC_Imm == 0) errt_PC_Imm = $time;
                    err_PC_Imm = err_PC_Imm + 1; bad = 1'b1;
                end
                if (en_PC_Four && (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref))) begin
                    if (err_PC_Four == 0) errt_PC_Four = $time;
                    err_PC_Four = err_PC_Four + 1; bad = 1'b1;
                end
                if (en_BrPC && (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref))) begin
                    if (err_BrPC == 0) errt_BrPC = $time;
                    err_BrPC = err_BrPC + 1; bad = 1'b1;
                end
                if (en_PcSel && (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref))) begin
                    if (err_PcSel == 0) errt_PcSel = $time;
                    err_PcSel = err_PcSel + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        for (i = 0; i < 4000; i = i + 1) begin
            Cur_PC = $random;
            case ($random & 3)
                0: Imm = $random;
                1: Imm = -({$random} % 1024);
                2: Imm = {$random} % 1024;
                default: Imm = {{20{1'b1}}, 12'h000} | ($random & 32'hFFF);
            endcase
            JalrSel = $random; Branch = $random; AluResult = $random;
            if ((i % 5) == 0) AluResult[0] = 1'b1;
            #5 check(); #5;
        end
        $finish;
    end


    final begin
        if (err_PC_Imm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", err_PC_Imm, errt_PC_Imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (err_PC_Four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", err_PC_Four, errt_PC_Four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (err_BrPC) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", err_BrPC, errt_BrPC);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (err_PcSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", err_PcSel, errt_PcSel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
