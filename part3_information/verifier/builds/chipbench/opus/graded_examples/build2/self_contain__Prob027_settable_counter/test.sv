`timescale 1 ps/1 ps

// Settable hex counter with number/zero registered one cycle behind the
// internal count.  Clock period 10; inputs change right after posedges;
// outputs compared at every negedge and 1 unit before every posedge.  Stimulus: free counting through
// several wraps, set with every set_num value (incl. 0 and F), consecutive
// sets, random set traffic; asynchronous resets asserted between a posedge
// and the next negedge (outputs must be 0 at once), short rst_n pulses without
// a clock edge, and set active around reset release.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, set;
    logic [3:0] set_num;
    wire  [3:0] number_ref, number_dut;
    wire        zero_ref, zero_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_n = 0, errortime_n = 0, errors_z = 0, errortime_z = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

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

    task automatic cyc(input logic s, input logic [3:0] n);
        @(posedge clk) begin set <= s; set_num <= n; end
    endtask

    task automatic async_reset(input int cycles);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) cyc($urandom, $urandom);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0; set = 1'b0; set_num = 4'd0;
        #23 rst_n = 1'b1;
        // free running through 3 wraps
        repeat (50) cyc(0, $urandom);
        // set to every value, then let it count a bit
        for (int v = 0; v < 16; v++) begin
            cyc(1, v[3:0]);
            repeat ($urandom_range(0, 4)) cyc(0, $urandom);
        end
        // consecutive sets
        for (int v = 15; v >= 0; v--) cyc(1, v[3:0]);
        repeat (3) begin cyc(1, 4'd0); cyc(1, 4'd0); cyc(0, 4'd5); cyc(1, 4'd15); cyc(0, 4'd0); end
        cyc(0, 0);
        // set while the counter is about to wrap
        repeat (20) cyc(0, 0);
        // resets
        async_reset(2);
        repeat (5) cyc(0, $urandom);
        async_reset(0);
        cyc(1, 4'd7); cyc(0, 0);
        short_pulse();
        repeat (5) cyc(0, $urandom);
        // set active at reset release
        @(posedge clk); #2 rst_n = 1'b0;
        cyc(1, 4'd9);
        @(negedge clk); #2 rst_n = 1'b1;
        repeat (4) cyc(1, 4'd9);
        repeat (4) cyc(0, 0);
        // random traffic
        repeat (1500) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 25) cyc(1, $urandom);
            else if (r < 27) async_reset($urandom_range(0, 3));
            else if (r < 29) short_pulse();
            else cyc(0, $urandom);
        end
        repeat (20) cyc(0, 0);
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
