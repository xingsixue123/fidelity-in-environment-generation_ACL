`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_ALUResult = 0; int tb_errtime_ALUResult = 0; bit tb_en_ALUResult = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    wire  [31:0] ALUResult_ref;
    wire  [31:0] ALUResult_dut;


    function automatic logic [31:0] tb_corner(input int k);
        case (k)
            0: return 32'h0000_0000; 1: return 32'h0000_0001; 2: return 32'hFFFF_FFFF;
            3: return 32'h8000_0000; 4: return 32'h7FFF_FFFF; 5: return 32'h0000_001F;
            6: return 32'h0000_0020; 7: return 32'hFFFF_FFE1; 8: return 32'h8000_0001;
            default: return $urandom;
        endcase
    endfunction


    RefModule good1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref) );

    TopModule top_module1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_ALUResult && $isunknown(ALUResult_ref)) tb_refx++;
        if (tb_en_ALUResult && (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref))) begin
            if (tb_err_ALUResult == 0) tb_errtime_ALUResult = $time;
            tb_err_ALUResult++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        SrcA = 0; SrcB = 0; Operation = 0;
        tb_chk = 1;
        // every operation code (including the unspecified 4'b1011, which is a don't care) with
        // corner operands
        for (int op = 0; op < 16; op++)
            for (int i = 0; i < 10; i++)
                for (int j = 0; j < 10; j++) begin
                    @(posedge clk); Operation <= op[3:0]; SrcA <= tb_corner(i); SrcB <= tb_corner(j);
                end
        // equal operands for the comparisons
        for (int op = 8; op < 16; op++)
            repeat (20) begin
                logic [31:0] v; v = (op[0]) ? tb_corner($urandom_range(0,9)) : $urandom;
                @(posedge clk); Operation <= op[3:0]; SrcA <= v; SrcB <= v;
            end
        // random operands, random shift amounts (upper SrcB bits set to check that only SrcB[4:0] is used)
        repeat (3000) begin
            @(posedge clk);
            Operation <= $urandom;
            SrcA <= ($urandom_range(0,3) == 0) ? tb_corner($urandom_range(0,9)) : $urandom;
            SrcB <= ($urandom_range(0,3) == 0) ? tb_corner($urandom_range(0,9)) :
                    ($urandom_range(0,2) == 0) ? ($urandom & 32'hFFFF_FF00) | $urandom_range(0,31) : $urandom;
        end
        // signed vs unsigned comparison corner: different signs
        repeat (200) begin
            @(posedge clk);
            Operation <= 4'b1100 | $urandom_range(0,3);
            SrcA <= $urandom | (($urandom_range(0,1)) << 31);
            SrcB <= $urandom & 32'h7FFF_FFFF;
        end
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", tb_err_ALUResult, tb_errtime_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
