`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    wire  [31:0] PC_Imm_ref;
    wire  [31:0] PC_Imm_dut;
    wire  [31:0] PC_Four_ref;
    wire  [31:0] PC_Four_dut;
    wire  [31:0] BrPC_ref;
    wire  [31:0] BrPC_dut;
    wire  PcSel_ref;
    wire  PcSel_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_PC_Imm = 0, errt_PC_Imm = 0;
    integer err_PC_Four = 0, errt_PC_Four = 0;
    integer err_BrPC = 0, errt_BrPC = 0;
    integer err_PcSel = 0, errt_PcSel = 0;

    RefModule  good1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref),
        .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref),
        .PcSel(PcSel_ref) );

    TopModule  top_module1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut),
        .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut),
        .PcSel(PcSel_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref)) begin   // reference X bits = don't care
                if (err_PC_Imm == 0) errt_PC_Imm = $time;
                err_PC_Imm = err_PC_Imm + 1;
                bad = 1'b1;
            end
            if (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref)) begin   // reference X bits = don't care
                if (err_PC_Four == 0) errt_PC_Four = $time;
                err_PC_Four = err_PC_Four + 1;
                bad = 1'b1;
            end
            if (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref)) begin   // reference X bits = don't care
                if (err_BrPC == 0) errt_BrPC = $time;
                err_BrPC = err_BrPC + 1;
                bad = 1'b1;
            end
            if (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref)) begin   // reference X bits = don't care
                if (err_PcSel == 0) errt_PcSel = $time;
                err_PcSel = err_PcSel + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        // every control combination with corner values
        for (i = 0; i < 64; i = i + 1) begin
            @(negedge clk);
            JalrSel = i[0]; Branch = i[1]; AluResult = {$urandom, i[2]};
            Cur_PC = (i[5:3] == 0) ? 9'd0 : (i[5:3] == 1) ? 9'h1FF : $urandom;
            Imm = (i[5:3] == 2) ? 32'hFFFFFFFF : (i[5:3] == 3) ? 32'hFFFFFE00 : (i[5:3] == 4) ? 32'h7FFFFFFF : $urandom;
        end
        repeat (3000) begin
            @(negedge clk);
            Cur_PC = $urandom; JalrSel = $urandom; Branch = $urandom; AluResult = $urandom;
            case ($urandom % 4)
                0: Imm = $urandom;
                1: Imm = {{20{1'b1}}, 12'($urandom)};       // small negative offsets
                2: Imm = 12'($urandom);                      // small positive offsets
                default: Imm = -{23'd0, Cur_PC} + ($urandom % 9) - 4;   // wrap-around near zero
            endcase
        end
        @(negedge clk);
        #1 $finish;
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
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
