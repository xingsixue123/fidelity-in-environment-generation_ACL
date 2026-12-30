`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic valid_a;
    logic data_a;
    wire  ready_a_ref;
    wire  ready_a_dut;
    wire  valid_b_ref;
    wire  valid_b_dut;
    wire  [5:0] data_b_ref;
    wire  [5:0] data_b_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_ready_a = 0, errt_ready_a = 0;
    integer err_valid_b = 0, errt_valid_b = 0;
    integer err_data_b = 0, errt_data_b = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin   // reference X bits = don't care
                if (err_ready_a == 0) errt_ready_a = $time;
                err_ready_a = err_ready_a + 1;
                bad = 1'b1;
            end
            if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin   // reference X bits = don't care
                if (err_valid_b == 0) errt_valid_b = $time;
                err_valid_b = err_valid_b + 1;
                bad = 1'b1;
            end
            if (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref)) begin   // reference X bits = don't care
                if (err_data_b == 0) errt_data_b = $time;
                err_data_b = err_data_b + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; valid_a = 1'b0; data_a = 1'b0;
        repeat (3) @(negedge clk);
        // bits presented in the very first cycle after release are not received (ready_a still 0)
        rst_n = 1'b1; valid_a = 1'b1; data_a = 1'b1;
        repeat (24) begin @(negedge clk); valid_a = 1'b1; data_a = $urandom; end   // continuous stream
        for (k = 0; k < 3000; k = k + 1) begin
            @(negedge clk);
            valid_a = ($urandom % 4 != 0); data_a = $urandom;
            if (k % 500 == 333) begin
                // reset in the middle of a word discards the partial word
                @(posedge clk); #3 rst_n = 1'b0;
                repeat (1 + $urandom % 2) @(negedge clk);
                rst_n = 1'b1; valid_a = $urandom; data_a = $urandom;
            end
        end
        @(negedge clk); valid_a = 0; repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", err_ready_a, errt_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", err_valid_b, errt_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (err_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", err_data_b, errt_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
