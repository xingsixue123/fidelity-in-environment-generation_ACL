`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_clk_out = 0; int tb_errtime_clk_out = 0; bit tb_en_clk_out = 1;

    // ---------------- clocks ----------------
    logic clk_in = 1'b0;
    initial forever #5 clk_in = ~clk_in;

    // ---------------- DUT inputs / outputs ----------------
    logic rst;
    wire  clk_out_ref;
    wire  clk_out_dut;

    RefModule good1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out(clk_out_ref) );

    TopModule top_module1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out(clk_out_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_clk_out && $isunknown(clk_out_ref)) tb_refx++;
        if (tb_en_clk_out && (clk_out_ref !== (clk_out_ref ^ clk_out_dut ^ clk_out_ref))) begin
            if (tb_err_clk_out == 0) tb_errtime_clk_out = $time;
            tb_err_clk_out++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk_in) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1;
        #1 rst = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk_in);
        #2 rst = 1;
        repeat (87 * 6) @(posedge clk_in);
        // asynchronous resets at different points of the 87-cycle frame (clk_out must drop at once)
        repeat (12) begin
            repeat ($urandom_range(1,180)) @(posedge clk_in);
            #($urandom_range(1,4)) rst = 0;
            repeat ($urandom_range(0,2)) @(posedge clk_in);
            #($urandom_range(1,4)) rst = 1;
        end
        repeat (87 * 4) @(posedge clk_in);
        $finish;
    end

    final begin
        if (tb_err_clk_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", tb_err_clk_out, tb_errtime_clk_out);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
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
