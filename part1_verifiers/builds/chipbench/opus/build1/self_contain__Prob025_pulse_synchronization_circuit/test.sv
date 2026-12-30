`timescale 1 ps/1 ps

module tb();
    // clk_fast: period 20, edges at multiples of 10 (even times).
    // clk_slow: period 200 (10x slower), edges at 3 + 100k (odd times) -> never coincident.
    reg clk_fast = 1'b0, clk_slow = 1'b0;
    initial forever #10 clk_fast = ~clk_fast;
    initial begin #3; forever #100 clk_slow = ~clk_slow; end

    logic rst_n, data_in;
    wire  data_out_ref, data_out_dut;

    reg chk_en = 1'b1;
    integer errors = 0, samples = 0, err_data_out = 0, errt_data_out = 0;

    RefModule good1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    task automatic tb_sample;
        if (chk_en) begin
            samples = samples + 1;
            if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
                if (err_data_out == 0) errt_data_out = $time;
                err_data_out = err_data_out + 1;
                errors = errors + 1;
            end
        end
    endtask
    // data_out belongs to the slow domain: sampled 2 ps after every slow edge and every 40 ps
    // in between (so a pulse of the wrong width or phase is always seen)
    always @(posedge clk_slow) begin #2 tb_sample; #40 tb_sample; end
    always @(negedge clk_slow) begin #2 tb_sample; #40 tb_sample; end

    // one-fast-cycle pulse on data_in (driven at a clk_fast falling edge)
    task automatic pulse;
        @(negedge clk_fast); data_in = 1'b1;
        @(negedge clk_fast); data_in = 1'b0;
    endtask
    task automatic gap(input integer n);
        repeat (n) @(negedge clk_fast);
    endtask

    initial begin : stimulus
        integer k;
        rst_n = 1'b0; data_in = 1'b0;
        gap(25);
        @(negedge clk_fast); #4 rst_n = 1'b1;
        gap(30);
        // pulses at every phase of the slow clock (fast edge k = 0..9 within a slow period)
        for (k = 0; k < 40; k = k + 1) begin
            pulse;
            gap(40 + k % 10);
        end
        // pulses with random spacing (>= 35 fast cycles, i.e. > 3 slow cycles)
        for (k = 0; k < 300; k = k + 1) begin
            pulse;
            gap(35 + $urandom % 60);
            if (k % 100 == 50) begin
                // asynchronous reset while a pulse is travelling through the synchroniser
                pulse; gap(5 + $urandom % 25);
                #3 rst_n = 1'b0; gap(15 + $urandom % 10); #4 rst_n = 1'b1; gap(40);
            end
            if (k % 50 == 20) begin
                // asynchronous reset while data_out is high: data_out must drop at once
                pulse;
                while (data_out_ref !== 1'b1) @(negedge clk_fast);
                #3 rst_n = 1'b0; gap(15); #4 rst_n = 1'b1; gap(40);
            end
        end
        gap(80);
        #1 $finish;
    end

    final begin
        if (err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_data_out, errt_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
