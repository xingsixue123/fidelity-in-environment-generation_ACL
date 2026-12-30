`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_data_out = 0;
    int errortime_data_out = 0;

    reg clk_fast = 0;
    initial forever #5 clk_fast = ~clk_fast;
    reg clk_slow = 0;
    initial begin #52 clk_slow = 1; forever #50 clk_slow = ~clk_slow; end

    logic rst_n;
    logic data_in;
    logic data_out_ref;
    logic data_out_dut;

    task automatic pulse_after(input int gap);       // gap fast cycles low, then one fast cycle high
        repeat (gap) @(posedge clk_fast) data_in <= 1'b0;
        @(posedge clk_fast) data_in <= 1'b1;
        @(posedge clk_fast) data_in <= 1'b0;
    endtask

    RefModule good1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_dut) );

    wire tb_match = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));

    always @(posedge clk_fast, negedge clk_fast, posedge clk_slow, negedge clk_slow) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
            if (errors_data_out == 0) errortime_data_out = $time;
            errors_data_out++;
        end
    end

    initial begin
        rst_n <= 1'b0; data_in <= 1'b0;
        repeat (12) @(posedge clk_fast);
        #1 rst_n = 1'b1;
        // pulses at every phase relative to the slow clock
        for (int i = 0; i < 30; i++) pulse_after(40 + i);
        repeat (100) pulse_after(30 + $urandom % 150);
        // asynchronous reset while a pulse is in flight
        pulse_after(40);
        repeat (12) @(posedge clk_fast);
        #1 rst_n = 1'b0;
        repeat (150) @(posedge clk_fast);
        #1 rst_n = 1'b1;
        repeat (60) pulse_after(30 + $urandom % 150);
        repeat (400) @(posedge clk_fast);
        #1 $finish;
    end

    final begin
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
