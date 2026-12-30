`timescale 1 ps/1 ps

// Synchronous FIFO, default parameters (WIDTH=8, DEPTH=16).
// Clock period 10 (posedges at 5,15,...). winc/rinc/wdata change right after
// posedges; wfull, rempty and rdata are compared at every negedge and 2 units
// before every posedge.
// Traffic phases: fill to full (and keep pushing), drain to empty (and keep
// popping), simultaneous read+write at every fill level, random mixes.
// Resets are asserted/released 1 time unit before a posedge (after the late sample) so that synchronous
// and asynchronous reset implementations look the same at the sample points.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, winc, rinc;
    logic [7:0] wdata;
    wire        wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire  [7:0] rdata_ref, rdata_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_wfull = 0, errortime_wfull = 0;
    int errors_rempty = 0, errortime_rempty = 0;
    int errors_rdata = 0, errortime_rdata = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    wire [9:0] all_ref = {wfull_ref, rempty_ref, rdata_ref};
    wire [9:0] all_dut = {wfull_dut, rempty_dut, rdata_dut};

    // sampled at every negedge and 2 time units before every posedge
    event smp;
    always @(negedge clk) begin -> smp; #3 -> smp; end
    always @(smp) begin
        samples++;
        if (all_ref !== (all_ref ^ all_dut ^ all_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
            if (errors_wfull == 0) errortime_wfull = $time;
            errors_wfull++;
        end
        if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
            if (errors_rempty == 0) errortime_rempty = $time;
            errors_rempty++;
        end
        if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
            if (errors_rdata == 0) errortime_rdata = $time;
            errors_rdata++;
        end
    end

    task automatic cyc(input logic w, input logic r);
        @(posedge clk) begin winc <= w; rinc <= r; wdata <= $urandom; end
    endtask

    task automatic do_reset(input int n);
        @(negedge clk); #4 rst_n = 0;
        repeat (n) cyc($urandom, $urandom);
        @(negedge clk); #4 rst_n = 1;
    endtask

    task automatic rnd(input int n, input int pw, input int pr);
        repeat (n) cyc($urandom_range(0, 99) < pw, $urandom_range(0, 99) < pr);
    endtask

    initial begin
        rst_n = 0; winc = 0; rinc = 0; wdata = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); #4 rst_n = 1;
        // read from empty FIFO
        repeat (3) cyc(0, 1);
        // single write, single read
        cyc(1, 0); cyc(0, 0); cyc(0, 1); cyc(0, 0); cyc(0, 1); cyc(0, 0);
        // write + read in the same cycle on an empty FIFO
        cyc(1, 1); cyc(0, 0); cyc(1, 1); cyc(1, 1); cyc(0, 1); cyc(0, 0);
        // fill to full and keep writing
        repeat (20) cyc(1, 0);
        // simultaneous read and write while full
        repeat (3) cyc(1, 1);
        cyc(0, 0);
        // drain to empty and keep reading
        repeat (20) cyc(0, 1);
        // fill again then alternate at full boundary
        repeat (16) cyc(1, 0);
        repeat (4) begin cyc(0, 1); cyc(1, 0); end
        // read+write at every level
        for (int lvl = 0; lvl <= 16; lvl++) begin
            do_reset(1);
            repeat (lvl) cyc(1, 0);
            repeat (3) cyc(1, 1);
            cyc(0, 0);
            cyc(1, 0);
            cyc(0, 1);
        end
        // reset while full / while partly filled
        repeat (17) cyc(1, 0);
        do_reset(2);
        repeat (3) cyc(0, 1);
        repeat (5) cyc(1, 0);
        do_reset(1);
        repeat (5) cyc(1, 1);
        repeat (5) cyc(0, 1);
        // random traffic with different read/write biases
        for (int k = 0; k < 40; k++) begin
            rnd($urandom_range(20, 120), $urandom_range(10, 90), $urandom_range(10, 90));
            if ($urandom_range(0, 9) == 0) do_reset($urandom_range(1, 3));
        end
        rnd(500, 50, 50);
        rnd(300, 80, 30);
        rnd(300, 30, 80);
        cyc(0, 0);
        repeat (3) @(posedge clk);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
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
