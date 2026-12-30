`timescale 1 ps/1 ps

// Decimal up/down counter; zero is registered from the present value of number
// (high in the cycle after number was 0).  Clock period 10; mode changes right
// after posedges; outputs compared at every negedge and 1 unit before every posedge.  Stimulus: long up runs
// (wrap 9->0), long down runs (wrap 0->9), direction changes at every count value
// (in particular at 0 and 9), random modes, asynchronous resets asserted between
// a posedge and the next negedge (checked while low), short rst_n pulses.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, mode;
    wire  [3:0] number_ref, number_dut;
    wire        zero_ref, zero_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_n = 0, errortime_n = 0, errors_z = 0, errortime_z = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if ({number_ref, zero_ref} !== ({number_ref, zero_ref} ^ {number_dut, zero_dut} ^ {number_ref, zero_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin
            if (errors_n == 0) errortime_n = $time;
            errors_n++;
        end
        if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
            if (errors_z == 0) errortime_z = $time;
            errors_z++;
        end
    end

    task automatic cyc(input logic m);
        @(posedge clk) mode <= m;
    endtask

    task automatic async_reset(input int cycles);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) cyc($urandom);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0; mode = 1'b1;
        #23 rst_n = 1'b1;
        repeat (35) cyc(1);
        repeat (35) cyc(0);
        // change direction at each value
        for (int v = 0; v < 10; v++) begin
            repeat (v + 1) cyc(1);
            repeat (3) cyc(0);
            repeat (2) cyc(1);
            cyc(0);
        end
        repeat (12) begin cyc(0); cyc(1); end
        // reset from down mode (first edge after reset: 0 -> 9)
        async_reset(2);
        repeat (12) cyc(0);
        async_reset(1);
        repeat (12) cyc(1);
        short_pulse();
        repeat (6) cyc(0);
        short_pulse();
        repeat (6) cyc(1);
        repeat (2000) begin
            int r;
            r = $urandom_range(0, 199);
            if (r < 2) async_reset($urandom_range(0, 3));
            else if (r < 4) short_pulse();
            else if (r < 60) repeat ($urandom_range(1, 14)) cyc(mode);
            else cyc($urandom);
        end
        repeat (5) cyc(1);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors_n) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errors_n, errortime_n);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (errors_z) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_z, errortime_z);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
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
