`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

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

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_ready_a = 0, errt_ready_a = 0;
    integer err_valid_b = 0, errt_valid_b = 0;
    integer err_data_out = 0, errt_data_out = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut) );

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
            if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin   // reference X bits = don't care
                if (err_data_out == 0) errt_data_out = $time;
                err_data_out = err_data_out + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(negedge clk); rst_n = 1'b0; chk_en = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1; chk_en = 1'b1;
    endtask

    initial begin : stimulus

        integer k, mode;
        chk_en = 1'b0; rst_n = 1'b0; valid_a = 1'b0; ready_b = 1'b0; data_in = 8'd0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1; chk_en = 1'b1;
        // full speed both sides
        repeat (20) begin @(negedge clk); valid_a = 1; ready_b = 1; data_in = $urandom; end
        // all 0xFF (maximum sum 1020)
        repeat (8) begin @(negedge clk); valid_a = 1; ready_b = 1; data_in = 8'hFF; end
        // downstream stalls while the output is valid -> back-pressure on the input
        repeat (12) begin @(negedge clk); valid_a = 1; ready_b = 0; data_in = $urandom; end
        repeat (6) begin @(negedge clk); valid_a = 1; ready_b = $urandom; data_in = $urandom; end
        // ready_b low while accumulating (first input of a group with ready_b = 0)
        repeat (10) begin @(negedge clk); valid_a = $urandom; ready_b = 0; data_in = $urandom; if (valid_b_ref) ready_b = ($urandom % 3 == 0); end
        for (k = 0; k < 4000; k = k + 1) begin
            @(negedge clk);
            mode = (k / 500) % 4;
            data_in = $urandom;
            case (mode)
                0: begin valid_a = ($urandom % 4 != 0); ready_b = ($urandom % 4 != 0); end
                1: begin valid_a = $urandom;            ready_b = $urandom; end
                2: begin valid_a = 1'b1;                ready_b = ($urandom % 5 == 0); end
                default: begin valid_a = ($urandom % 5 == 0); ready_b = 1'b1; end
            endcase
            if (k % 900 == 899) tb_reset_pulse(1 + $urandom % 3);
        end
        @(negedge clk); valid_a = 0; ready_b = 1; repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", err_ready_a, errt_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", err_valid_b, errt_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_data_out, errt_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
