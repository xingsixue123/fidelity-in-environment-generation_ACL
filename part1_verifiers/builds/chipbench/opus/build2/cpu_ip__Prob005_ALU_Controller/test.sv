`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_Operation = 0; int tb_errtime_Operation = 0; bit tb_en_Operation = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire  [3:0] Operation_ref;
    wire  [3:0] Operation_dut;

    RefModule good1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref) );

    TopModule top_module1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_Operation && $isunknown(Operation_ref)) tb_refx++;
        if (tb_en_Operation && (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref))) begin
            if (tb_err_Operation == 0) tb_errtime_Operation = $time;
            tb_err_Operation++;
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
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        tb_chk = 1;
        // exhaustive: every (ALUOp, Funct7, Funct3) combination
        for (int i = 0; i < 4096; i++) begin
            @(posedge clk); {ALUOp, Funct7, Funct3} <= i[11:0];
        end
        // random order, biased toward the two special Funct7 values
        repeat (1000) begin
            @(posedge clk);
            ALUOp <= $urandom; Funct3 <= $urandom;
            case ($urandom_range(0,2))
                0: Funct7 <= 7'b0000000; 1: Funct7 <= 7'b0100000; default: Funct7 <= $urandom;
            endcase
        end
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", tb_err_Operation, tb_errtime_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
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
