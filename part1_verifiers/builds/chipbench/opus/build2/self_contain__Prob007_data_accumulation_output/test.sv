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
    int tb_err_data_out = 0; int tb_errtime_data_out = 0; bit tb_en_data_out = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    wire  ready_a_ref;
    wire  ready_a_dut;
    wire  valid_b_ref;
    wire  valid_b_dut;
    wire  [9:0] data_out_ref;
    wire  [9:0] data_out_dut;


    // reset kind (sync/async) not specified: outputs are not compared while rst_n is low
    always_comb begin tb_en_ready_a = rst_n; tb_en_valid_b = rst_n; tb_en_data_out = rst_n; end
    task automatic tb_phase(input int n, input int pv, input int pr);
        repeat (n) @(posedge clk) begin
            valid_a <= ($urandom_range(0,99) < pv); ready_b <= ($urandom_range(0,99) < pr);
            data_in <= ($urandom_range(0,4) == 0) ? 8'hFF : $urandom;
        end
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut) );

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
        if (tb_en_data_out && $isunknown(data_out_ref)) tb_refx++;
        if (tb_en_data_out && (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
            if (tb_err_data_out == 0) tb_errtime_data_out = $time;
            tb_err_data_out++;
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
        rst_n = 1; data_in = 0; valid_a = 0; ready_b = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        tb_phase(40, 100, 100);     // full throughput, no bubbles
        tb_phase(40, 100, 0);       // downstream stalls: ready_a drops, data held
        tb_phase(40, 100, 50);
        tb_phase(40, 50, 100);
        tb_phase(20, 100, 100);
        // first input of a group arriving while downstream is not ready (valid_b low)
        tb_phase(4, 100, 100);
        @(posedge clk) begin valid_a <= 0; ready_b <= 1; end
        @(posedge clk) begin valid_a <= 1; ready_b <= 0; data_in <= 8'd7; end
        tb_phase(10, 100, 0);
        tb_phase(10, 100, 100);
        // all-ones data (maximum sum 1020)
        repeat (16) @(posedge clk) begin valid_a <= 1; ready_b <= 1; data_in <= 8'hFF; end
        // reset in the middle of a group / while valid_b is waiting (held across clock edges)
        tb_phase(6, 100, 0);
        @(posedge clk) #2 rst_n = 0;
        repeat (2) @(posedge clk) begin valid_a <= 1; ready_b <= 0; data_in <= $urandom; end
        #3 rst_n = 1;
        tb_phase(3000, 70, 70);
        tb_phase(500, 90, 30);
        tb_phase(500, 30, 90);
        @(posedge clk) begin valid_a <= 0; ready_b <= 1; end
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", tb_err_ready_a, tb_errtime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (tb_err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", tb_err_valid_b, tb_errtime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (tb_err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", tb_err_data_out, tb_errtime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
