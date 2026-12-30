`timescale 1 ps/1 ps
// The design must contain the provided bit_8_AND/bit_8_OR/bit_8_ADDER/mux_2X1 modules (the testbench does not define them).

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_out_c = 0; int tb_errtime_out_c = 0; bit tb_en_out_c = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    wire  [7:0] out_c_ref;
    wire  [7:0] out_c_dut;

    RefModule good1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref) );

    TopModule top_module1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_out_c && $isunknown(out_c_ref)) tb_refx++;
        if (tb_en_out_c && (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref))) begin
            if (tb_err_out_c == 0) tb_errtime_out_c = $time;
            tb_err_out_c++;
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
        in_A = 0; in_B = 0; in_operation = 0;
        tb_chk = 1;
        // corners for every operation
        for (int op = 0; op < 4; op++)
            for (int i = 0; i < 6; i++)
                for (int j = 0; j < 6; j++) begin
                    @(posedge clk);
                    in_operation <= op[1:0];
                    case (i) 0: in_A <= 8'h00; 1: in_A <= 8'hFF; 2: in_A <= 8'h80; 3: in_A <= 8'h01; 4: in_A <= 8'h7F; default: in_A <= $urandom; endcase
                    case (j) 0: in_B <= 8'h00; 1: in_B <= 8'hFF; 2: in_B <= 8'h80; 3: in_B <= 8'h01; 4: in_B <= 8'h7F; default: in_B <= $urandom; endcase
                end
        repeat (8000) @(posedge clk) begin in_A <= $urandom; in_B <= $urandom; in_operation <= $urandom; end
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", tb_err_out_c, tb_errtime_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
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
