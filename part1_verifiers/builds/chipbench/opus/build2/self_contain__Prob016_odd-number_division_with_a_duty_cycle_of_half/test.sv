`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_clk_out7 = 0; int tb_errtime_clk_out7 = 0; bit tb_en_clk_out7 = 1;

    // ---------------- clocks ----------------
    logic clk_in = 1'b0;
    initial forever #5 clk_in = ~clk_in;

    // ---------------- DUT inputs / outputs ----------------
    logic rst;
    wire  clk_out7_ref;
    wire  clk_out7_dut;


    // the output changes on both clock edges: it is sampled 2 ps after every edge
    always @(posedge clk_in or negedge clk_in) begin #2; if (tb_chk) tb_check(); end
    // reset kind not specified: not compared while rst is low (reset held for more than a full
    // clock cycle, so a synchronous reset of the negedge flop also takes effect)
    always_comb tb_en_clk_out7 = rst;


    RefModule good1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_ref) );

    TopModule top_module1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_clk_out7 && $isunknown(clk_out7_ref)) tb_refx++;
        if (tb_en_clk_out7 && (clk_out7_ref !== (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref))) begin
            if (tb_err_clk_out7 == 0) tb_errtime_clk_out7 = $time;
            tb_err_clk_out7++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1;
        #1 rst = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk_in);
        #2 rst = 1;
        repeat (100) @(posedge clk_in);
        // reset released in the second half of a cycle
        #6 rst = 0;
        repeat (2) @(posedge clk_in);
        #7 rst = 1;
        repeat (100) @(posedge clk_in);
        repeat (20) begin
            repeat ($urandom_range(1,30)) @(posedge clk_in);
            #($urandom_range(1,9)) rst = 0;
            repeat ($urandom_range(2,3)) @(posedge clk_in);   // >= 1 full cycle: sync resets see both edges
            #($urandom_range(1,9)) rst = 1;
        end
        repeat (50) @(posedge clk_in);
        $finish;
    end

    final begin
        if (tb_err_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", tb_err_clk_out7, tb_errtime_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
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
