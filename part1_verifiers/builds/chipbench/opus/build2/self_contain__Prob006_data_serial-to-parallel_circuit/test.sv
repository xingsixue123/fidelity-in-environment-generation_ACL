`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_ready_a = 0; int tb_errtime_ready_a = 0; bit tb_en_ready_a = 1;
    int tb_err_valid_b = 0; int tb_errtime_valid_b = 0; bit tb_en_valid_b = 1;
    int tb_err_data_b = 0; int tb_errtime_data_b = 0; bit tb_en_data_b = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic valid_a;
    logic data_a;
    wire  ready_a_ref;
    wire  ready_a_dut;
    wire  valid_b_ref;
    wire  valid_b_dut;
    wire  [5:0] data_b_ref;
    wire  [5:0] data_b_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_ready_a && $isunknown(ready_a_ref)) tb_refx++;
        if (tb_en_ready_a && (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref))) begin
            if (tb_err_ready_a == 0) tb_errtime_ready_a = $time;
            tb_err_ready_a++;
            tb_any = 1'b1;
        end
        if (tb_en_valid_b && $isunknown(valid_b_ref)) tb_refx++;
        if (tb_en_valid_b && (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref))) begin
            if (tb_err_valid_b == 0) tb_errtime_valid_b = $time;
            tb_err_valid_b++;
            tb_any = 1'b1;
        end
        if (tb_en_data_b && $isunknown(data_b_ref)) tb_refx++;
        if (tb_en_data_b && (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref))) begin
            if (tb_err_data_b == 0) tb_errtime_data_b = $time;
            tb_err_data_b++;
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
        rst_n = 1; valid_a = 0; data_a = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        #2 rst_n = 1;            // valid_a=1 already: the bit at the first edge (ready_a=0) is not received
        repeat (30) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        // gaps in valid_a
        repeat (200) @(posedge clk) begin valid_a <= ($urandom_range(0,2) != 0); data_a <= $urandom; end
        // asynchronous reset in the middle of a word / while valid_b is high
        repeat (3) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        #2 rst_n = 0;
        @(posedge clk) begin valid_a <= 1; data_a <= 1; end
        #3 rst_n = 1;
        repeat (14) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        repeat (6) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        #1 rst_n = 0;
        #3 rst_n = 1;
        repeat (1500) begin
            @(posedge clk) begin valid_a <= ($urandom_range(0,3) != 0); data_a <= $urandom; end
            if ($urandom_range(0,99) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) begin valid_a <= $urandom; data_a <= $urandom; end
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (3) @(posedge clk) valid_a <= 0;
        $finish;
    end

    final begin
        if (tb_err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", tb_err_ready_a, tb_errtime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (tb_err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", tb_err_valid_b, tb_errtime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (tb_err_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", tb_err_data_b, tb_errtime_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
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
