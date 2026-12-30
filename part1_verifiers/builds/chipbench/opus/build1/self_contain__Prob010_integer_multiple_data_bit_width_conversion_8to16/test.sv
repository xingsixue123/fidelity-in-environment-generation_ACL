`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic valid_in;
    logic [7:0] data_in;
    wire  valid_out_ref;
    wire  valid_out_dut;
    wire  [15:0] data_out_ref;
    wire  [15:0] data_out_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_valid_out = 0, errt_valid_out = 0;
    integer err_data_out = 0, errt_data_out = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) begin   // reference X bits = don't care
                if (err_valid_out == 0) errt_valid_out = $time;
                err_valid_out = err_valid_out + 1;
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
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; valid_in = 1'b0; data_in = 8'd0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        for (k = 0; k < 8; k = k + 1) begin @(negedge clk); valid_in = 1; data_in = 8'hA0 + k; end
        @(negedge clk); valid_in = 0; repeat (2) @(negedge clk);
        // single byte then a pause: no output until the second byte
        @(negedge clk); valid_in = 1; data_in = 8'h5A; @(negedge clk); valid_in = 0; repeat (5) @(negedge clk);
        @(negedge clk); valid_in = 1; data_in = 8'hC3; @(negedge clk); valid_in = 0; repeat (2) @(negedge clk);
        for (k = 0; k < 3000; k = k + 1) begin
            @(negedge clk);
            valid_in = ((k / 500) % 2) ? ($urandom % 3 == 0) : ($urandom % 5 != 0);
            data_in = $urandom;
            if (k % 400 == 333) tb_reset_pulse(1 + $urandom % 3);
        end
        @(negedge clk); valid_in = 0; repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", err_valid_out, errt_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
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
